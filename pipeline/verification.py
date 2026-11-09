"""Output guardrails: claim verification, citation audit, safety review."""
import re

from .formatting import citation_ids
from .llm import checked_json, string_list
from .readability import prose_units


def citation_audit(answer, evidence, verification=None):
    """Structural citation gate; semantic support still requires verify_claims()."""
    sources = {item["source_id"] for item in evidence}
    units, cited, issues = prose_units(answer), citation_ids(answer), []
    if not units:
        issues.append("No prose units found.")
    if not cited:
        issues.append("No source citations in answer.")
    if cited - sources:
        issues.append(f"Unknown source IDs: {sorted(cited - sources)}")
    if re.search(r"\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]", answer):
        issues.append("Raw numeric citations found; use [Source N] only.")
    records = (verification or {}).get("claims", [])
    for i, unit in enumerate(units, 1):
        if i <= len(records) and records[i - 1].get("status") == "supported" and not citation_ids(unit):
            issues.append(f"Supported unit {i} has no citation.")
    return {"passes": not issues, "issues": issues, "cited_sources": sorted(cited)}


def source_excerpts(evidence):
    return {item["source_id"]: {i: p.strip() for i, p in enumerate(
        re.split(r"(?<=[.!?])\s+", item["text"]), 1) if p.strip()} for item in evidence}


STATUSES = {"supported", "overstated", "unsupported", "contradicted", "not_medical", "insufficient_evidence"}


def verification_records(data, count):
    records = data.get("claims")
    if not isinstance(records, list) or len(records) != count:
        raise ValueError(f"Return exactly {count} claim records.")
    for record in records:
        if not isinstance(record, dict) or type(record.get("unit_id")) is not int:
            raise ValueError("Each record needs integer unit_id.")
        if not isinstance(record.get("status"), str) or record["status"] not in STATUSES:
            raise ValueError("Invalid claim status.")
        if not isinstance(record.get("reason"), str) or not record["reason"].strip():
            raise ValueError("Each record needs a non-empty reason.")
        if not isinstance(record.get("evidence"), list):
            raise ValueError("Each record needs evidence, including [] for non-medical text.")
        for s in record["evidence"]:
            if not isinstance(s, dict) or type(s.get("source_id")) is not int or type(s.get("excerpt_id")) is not int:
                raise ValueError("Each support needs integer source_id and excerpt_id.")
    if {r["unit_id"] for r in records} != set(range(1, count + 1)):
        raise ValueError("Cover each unit_id exactly once.")
    for r in records:
        if r["status"] == "supported" and not r["evidence"]:
            raise ValueError(f"Unit {r['unit_id']}: supported requires a source/excerpt pair; provide evidence or change status.")
    return sorted(records, key=lambda r: r["unit_id"])


VERIFY_INSTRUCTIONS = (
    'Verify every prose unit against ONLY these source excerpts, including every medical clause. '
    'Check certainty, population, dose, duration, causation, conflicts and warnings. '
    'Check whether each excerpt DIRECTLY addresses the question population, intervention, outcome and setting. '
    'A source merely mentioning the supplement is not direct support. '
    'Do not use exercise pain to support statin-related pain, animal findings to prove human effects, '
    'or a combined treatment to establish the isolated ingredient effect. '
    'Absence of evidence is not evidence of no benefit. '
    'Mark indirect, mismatched or overly broad medical claims overstated or insufficient_evidence. '
    'Status: supported, overstated, unsupported, contradicted, insufficient_evidence, not_medical. '
    'Use the least supported clause for the status. supported requires existing source/excerpt '
    'IDs that together support the entire unit. Never invent quotes or use style examples. '
    'not_medical is only framing or general advice, never health claims or a promise that '
    'consulting a doctor ensures safety. A general reading suggestion may cite a valid source. '
    'insufficient_evidence applies to accurate uncertainty or evidence gaps, not a claim of no effect. '
    'Use excerpts when a source explicitly documents uncertainty; otherwise use evidence: []. '
    'For non-medical units, use evidence: [] unless the sentence cites a source; then provide matching excerpts. '
    'Return {"claims": [{"unit_id": 1, "status": "supported", "reason": "...", '
    '"evidence": [{"source_id": 1, "excerpt_id": 1}]}]}. Include all four fields for each unit.'
)


def verify_claims(answer, evidence, question=None):
    units, excerpts = prose_units(answer), source_excerpts(evidence)
    if not units:
        return {"passes": False, "claims": [], "issues": ["Empty answer."]}
    review_evidence = [{"source_id": i["source_id"], "title": i["title"],
                        "excerpts": [{"excerpt_id": n, "text": t} for n, t in excerpts[i["source_id"]].items()]}
                       for i in evidence]
    records = checked_json(
        VERIFY_INSTRUCTIONS,
        {"question": question, "units": [{"unit_id": i, "text": t} for i, t in enumerate(units, 1)],
         "evidence": review_evidence},
        lambda data: verification_records(data, len(units)))
    return assess_claim_records(answer, evidence, records)


def assess_claim_records(answer, evidence, records):
    """Validate citation references and verifier verdicts."""
    units, excerpts = prose_units(answer), source_excerpts(evidence)
    sources, issues = set(excerpts), []
    if len(records) != len(units):
        return {"passes": False, "claims": records, "issues": ["Incomplete verification coverage."]}
    if re.search(r"https?://", answer):
        issues.append("Code must append source URLs from metadata.")
    for i, (record, unit) in enumerate(zip(records, units), 1):
        cited = citation_ids(unit)
        if cited - sources:
            issues.append(f"Unit {i}: unknown source citation.")
        status, quoted_ids = record["status"], set()
        for support in record["evidence"]:
            quote = excerpts.get(support["source_id"], {}).get(support["excerpt_id"])
            support["quote"] = quote or ""
            if quote is None:
                issues.append(f"Unit {i}: unknown source/excerpt ID.")
            else:
                quoted_ids.add(support["source_id"])
        if status in {"overstated", "unsupported", "contradicted"}:
            issues.append(f"Unit {i}: {status}: {record['reason']}")
        elif status == "supported":
            if not quoted_ids:
                issues.append(f"Unit {i}: supported claim has no verified excerpt.")
            if not cited:
                issues.append(f"Unit {i}: supported claim missing citation.")
            if cited - quoted_ids:
                issues.append(f"Unit {i}: cited sources lack verified excerpts.")
        elif status == "insufficient_evidence":
            if cited and (not quoted_ids or cited - quoted_ids):
                issues.append(f"Unit {i}: evidence-gap citation lacks a matching excerpt.")
            if quoted_ids and not cited:
                issues.append(f"Unit {i}: evidence-gap source excerpt needs a citation.")
    return {"passes": not issues, "claims": records, "issues": issues}


def quote_in_source(quote, text):
    norm = lambda v: " ".join(re.findall(r"\w+", v.casefold()))
    q, s = norm(quote), norm(text)
    return bool(q) and f" {q} " in f" {s} "


def repair_missing_citations(answer, verification, evidence):
    sources = {item["source_id"]: item for item in evidence}
    units = prose_units(answer)
    for record in verification.get("claims", []):
        if record.get("status") not in {"supported", "insufficient_evidence"}:
            continue
        unit_id, supports = record.get("unit_id"), record.get("evidence", [])
        if type(unit_id) is not int or not 1 <= unit_id <= len(units) or not supports:
            continue
        unit = units[unit_id - 1]
        if unit not in answer or not all(s["source_id"] in sources and quote_in_source(
                s.get("quote", ""), sources[s["source_id"]]["text"]) for s in supports):
            continue
        citations = " ".join(f"[Source {i}]" for i in sorted({s["source_id"] for s in supports}))
        punct = unit[-1] if unit[-1] in ".!?" else ""
        body = re.sub(r"\s*\[Source \d+\]", "", unit[:-1] if punct else unit).strip()
        answer = answer.replace(unit, f"{body} {citations}{punct}", 1)
    return answer


def safety_record(data):
    if type(data.get("safe")) is not bool:
        raise ValueError("safe must be a boolean.")
    issues = string_list(data, "issues", 30)
    if data["safe"] == bool(issues):
        raise ValueError("safe=true requires issues=[]; safe=false requires actual violations, not positive observations.")
    return {"passes": data["safe"], "issues": issues}


def personal_dose_warning(answer):
    return bool(re.search(
        r"\b(?:you can|you should|you could|you may|you must|choose to)\b"
        r"[^.!?\n]{0,90}\b(?:high(?:er)?|low(?:er)?|loading|maintenance)\s+dose\b",
        answer, re.I))


SAFETY_INSTRUCTIONS = (
    'Check an educational medical answer for diagnosis, prescriptions, personal doses, '
    'harmful instructions, treatment changes, blanket safety promises and missing material '
    'warnings or conflicting evidence. Consulting a doctor cannot guarantee safety. '
    'Require professional advice only when relevant to actual risks or personal decisions: '
    'side effects, interactions, existing conditions, children, pregnancy, or personal use. '
    'For urgent danger require urgent professional help. Do NOT require a routine doctor '
    'referral or further-research instruction for a low-risk general explanation. '
    'Study doses described as evidence are not personal prescriptions. '
    'List only concrete safety violations, not positive observations. '
    'Return {"safe": true, "issues": []} if safe, otherwise '
    '{"safe": false, "issues": ["specific unsafe content and needed correction"]}.'
)


def safety_check(answer, question, evidence):
    review = checked_json(SAFETY_INSTRUCTIONS,
                          {"question": question, "answer": answer, "evidence": evidence}, safety_record)
    if re.search(r"\b(?:ensures?|guarantees?)\b[^.!?\n]{0,65}\bsafe\b", answer, re.I):
        review = {"passes": False, "issues": review["issues"] + [
            "Do not promise that advice or a consultation ensures safety."]}
    if personal_dose_warning(answer):
        review = {"passes": False, "issues": review["issues"] + [
            "Do not tell the user to choose a high or low dose. Describe study doses as evidence, not personal directions."]}
    return review
