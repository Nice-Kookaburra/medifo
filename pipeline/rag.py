"""The main pipeline runs these steps in order:

    1. extract claims   - split the user's text into separate medical claims
    2. find evidence    - search the dataset for each claim, then keep the best chunks
    3. write a draft    - the LLM answers using only that evidence
    4. check the draft  - verification, safety, readability, format and citations
    5. revise           - if a check fails, or the draft is hard to read, rewrite and re-check
    6. release          - return the most readable draft that passed every check

Around these steps, Pipeline.answer also scans the user's words for selling tricks
(marketing.py) and adds a "How this claim is sold" block when it finds any.
"""
from concurrent.futures import ThreadPoolExecutor

from . import config
from .formatting import (ABSTENTION, answer_body, append_source_links, format_check, insert_note,
                         normalize_numeric_citations)
from .generation import build_style_context, generate_answer, make_readable, revise_answer
from .readability import readability_quality, readability_revision_delta, smog_estimate
from .marketing import find_tactics, render_marketing
from .retrieval import (Retriever, evidence_instruction, evidence_mode_from_review, evidence_package,
                        extract_claims, format_context, merge_evidence, rerank_evidence, rewrite_queries)
from .verification import (assess_claim_records, citation_audit, drop_unsupported_sentences,
                           repair_missing_citations, safety_check, verify_claims)

MAX_PARALLEL_LLM_CALLS = 8


class Pipeline:
    def __init__(self, retriever=None, **retriever_kwargs):
        self.retriever = retriever or Retriever(**retriever_kwargs)
        self.style_context = build_style_context()
        self.thread_pool = ThreadPoolExecutor(max_workers=MAX_PARALLEL_LLM_CALLS)

    def answer(self, user_input, **options):
        """Answer one question and return a result dict.

        Two things happen here, around the steps in run_steps:
          - the user's own words are scanned for selling tricks (code only, instant)
          - if any are found, a "How this claim is sold" block goes into the answer,
            including when no answer could be released
        """
        check_options(user_input, options.get("top_k", 6), options.get("max_revisions", 1))
        found = find_tactics(user_input)
        result = self.run_steps(user_input, **options)
        result["marketing"] = found
        result["answer"] = insert_note(result["answer"], render_marketing(found))
        return result

    def run_steps(self, user_input, top_k=6, topic=None, max_revisions=1,
                  evidence_rerank=True, rerank_llm=True):
        """Steps 1 to 6 of the module docstring. If a step crashes, the result says which."""
        result = new_result()
        stage = "claim_extraction"
        try:
            # Step 1: extract claims
            claims = extract_claims(user_input)
            result["claims"] = claims
            if not claims:
                result["reason"] = "No medical claim or question was found."
                return result
            claims_text = "\n".join(f"{i}. {c}" for i, c in enumerate(claims, 1))

            # Step 2: find evidence
            stage = "query_rewriting_and_retrieval"
            result["retrieved_results"] = self.search_for_claims(claims, topic, top_k)
            results = merge_evidence(result["retrieved_results"])
            if evidence_rerank:
                results, review = rerank_evidence(claims_text, results, use_llm=rerank_llm)
            else:
                review = {"status": "disabled", "decisions": []}
            evidence = evidence_package(results)
            result.update(results=results, evidence=evidence, evidence_review=review)
            if not evidence:
                result["reason"] = "No evidence matched the selected corpus or topic."
                return result

            # Step 3: write the first draft
            stage = "generation"
            question = claims_text + "\n\n" + evidence_instruction(evidence_mode_from_review(review))
            draft = answer_body(generate_answer(question, format_context(results), self.style_context))
            result["draft_answer"] = draft

            # Steps 4 and 5: check the draft, revise it, and check again
            best = None  # the most readable check record that passed every check
            for attempt in range(max_revisions + 1):
                stage = "claim_verification"
                draft = normalize_numeric_citations(draft, evidence)
                # The safety check runs in a background thread while we verify.
                safety_job = self.thread_pool.submit(check_safety, draft, claims_text, evidence)
                draft, verification = verify_draft(draft, claims_text, evidence)
                stage = "safety_review"
                safety = safety_job.result()

                check = make_check_record(attempt, draft, evidence, verification, safety)
                if attempt > 0:
                    previous = result["checks"][-1]
                    check["readability_delta"] = readability_revision_delta(
                        previous["readability"], check["readability"])
                result["checks"].append(check)
                result["draft_readability"] = check["readability"]

                if passes_all_checks(check):
                    if is_more_readable(check, best):
                        best = check
                    if check["readability"]["target_met"]:
                        break  # good enough, stop early
                if attempt == max_revisions:
                    break  # no revisions left

                stage = "revision"
                try:
                    draft = revise_draft(question, check, evidence)
                except ValueError as exc:
                    result["revision_error"] = str(exc)
                    break

            # Step 6: release the best draft, or explain why none passed
            if best is not None:
                release(result, best, evidence)
            else:
                report_failed_checks(result)
        except Exception as exc:
            result["reason"] = f"{stage} failed: {type(exc).__name__}: {exc}"
            result["failure_stage"] = stage
            result["exception_type"] = type(exc).__name__
        return result

    def search_for_claims(self, claims, topic, top_k):
        """Search the dataset once per claim."""
        # Each rewrite is one LLM call, so all claims are rewritten at the same time.
        all_rewrites = self.thread_pool.map(rewrite_queries, claims)

        retrieved = []
        for claim, rewrites in zip(claims, all_rewrites):
            queries = remove_duplicates([claim] + rewrites)
            results = self.retriever.hybrid_search(queries, topic=topic, top_k=top_k)
            found_nothing = not results["ids"][0]
            if topic is not None and found_nothing:
                # Nothing is tagged with this topic, so search the whole dataset instead.
                results = self.retriever.hybrid_search(queries, topic=None, top_k=top_k)
            retrieved.append({"claim": claim, "queries": queries, "results": results})
        return retrieved


def check_options(user_input, top_k, max_revisions):
    if not isinstance(user_input, str) or not user_input.strip():
        raise ValueError("Please supply a non-empty question.")
    if type(top_k) is not int or not 1 <= top_k <= 10:
        raise ValueError("top_k must be between 1 and 10.")
    if type(max_revisions) is not int or not 0 <= max_revisions <= 3:
        raise ValueError("max_revisions must be between 0 and 3.")


def new_result():
    """The result starts as 'abstained'. Each step fills in more of it."""
    return {
        "answer": ABSTENTION,
        "status": "abstained",
        "released": False,
        "claims": [],
        "retrieved_results": [],
        "evidence": [],
        "draft_answer": None,
        "checks": [],
        "citation_audit": None,
        "evidence_review": None,
        "readability": smog_estimate(ABSTENTION),
        "draft_readability": None,
        "marketing": [],
        "results": merge_evidence([]),
    }


def remove_duplicates(items):
    """Remove repeats but keep the original order."""
    return list(dict.fromkeys(items))


def verify_draft(draft, user_input, evidence):
    """Check every sentence against the evidence and add any missing citations.

    Returns the draft (it may have new citations) and the verification report.
    """
    try:
        verification = verify_claims(draft, evidence, question=user_input)
        repaired = repair_missing_citations(draft, verification, evidence)
        if repaired != draft:
            draft = repaired
            verification = assess_claim_records(draft, evidence, verification["claims"])
    except ValueError as exc:
        # The LLM gave an unusable reply, so treat the draft as failing.
        verification = {"passes": False, "claims": [], "issues": [str(exc)]}
    return draft, verification


def check_safety(draft, user_input, evidence):
    try:
        return safety_check(draft, user_input, evidence)
    except ValueError as exc:
        # The LLM gave an unusable reply, so treat the draft as failing.
        return {"passes": False, "issues": [str(exc)]}


def make_check_record(attempt, draft, evidence, verification, safety):
    """Everything we measured about one draft."""
    return {
        "attempt": attempt,
        "draft": draft,
        "verification": verification,
        "readability": smog_estimate(draft),
        "readability_quality": readability_quality(draft),
        "safety": safety,
        "formatting": format_check(draft),
        "citation_audit": citation_audit(draft, evidence),
    }


def passes_all_checks(check):
    return (check["verification"]["passes"]
            and check["safety"]["passes"]
            and check["formatting"]["passes"]
            and check["citation_audit"]["passes"])


def is_more_readable(check, best):
    """A lower SMOG grade means the text is easier to read."""
    if best is None:
        return True
    grade = check["readability"]["grade"]
    best_grade = best["readability"]["grade"]
    return grade is not None and grade < best_grade


def revise_draft(question, check, evidence):
    """Make a better draft from one that failed.

    First try the cheap fix: if only a few sentences were rejected, drop them.
    Otherwise ask the LLM to rewrite the draft, using the failed checks as feedback.
    """
    if check["safety"]["passes"] and check["citation_audit"]["passes"]:
        trimmed = drop_unsupported_sentences(check["draft"], check["verification"])
        if trimmed:
            # Fewer sentences makes the SMOG score worse. Keep the trimmed draft unless it got too hard.
            # It is checked again next round, and release() labels it if it misses the target.
            trimmed = answer_body(make_readable(trimmed))
            grade = smog_estimate(trimmed)["grade"]
            if grade is not None and grade <= config.SMOG_CEILING:
                return trimmed

    verification = check["verification"]
    citations = check["citation_audit"]
    if not citations["passes"]:
        # Report citation problems as verification problems so the LLM fixes them too.
        citation_issues = ["Citation audit: " + issue for issue in citations["issues"]]
        verification = dict(verification)
        verification["passes"] = False
        verification["issues"] = verification["issues"] + citation_issues

    revised = revise_answer(question, check["draft"], evidence, verification,
                            check["readability"], check["safety"], check["formatting"])
    return answer_body(revised)


def release(result, best, evidence):
    """Fill in the result with the best draft that passed every check."""
    readability = best["readability"]
    result["answer"] = append_source_links(best["draft"], evidence)
    result["released"] = True
    result["readability"] = readability
    result["citation_audit"] = best["citation_audit"]
    result["best_valid_attempt"] = best["attempt"]
    if readability["target_met"]:
        result["status"] = "passed"
    else:
        result["status"] = "readability_target_missed"
        result["warning"] = "Estimated SMOG target not met; best verified draft retained."


def report_failed_checks(result):
    """No draft passed, so list what was wrong with the last one."""
    last = result["checks"][-1]
    issues = (last["verification"]["issues"] + last["safety"]["issues"]
              + last["formatting"]["issues"] + last["citation_audit"]["issues"])
    result["reason"] = "Final checks failed: " + "; ".join(issues)
    result["failure_stage"] = "final_checks"
