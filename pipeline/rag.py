"""Orchestration: claims -> retrieval -> draft -> verify/safety/format -> revise -> release."""
from .formatting import (ABSTENTION, answer_body, append_source_links, format_check,
                         normalize_numeric_citations)
from .generation import build_style_context, generate_answer, revise_answer
from .readability import readability_quality, readability_revision_delta, smog_estimate
from .retrieval import (Retriever, evidence_instruction, evidence_mode_from_review, evidence_package,
                        extract_claims, format_context, merge_evidence, rerank_evidence, rewrite_queries)
from .verification import (assess_claim_records, citation_audit, repair_missing_citations,
                           safety_check, verify_claims)


class Pipeline:
    def __init__(self, retriever=None, **retriever_kwargs):
        self.retriever = retriever or Retriever(**retriever_kwargs)
        self.style_context = build_style_context()

    def answer(self, user_input, top_k=6, topic=None, max_revisions=3,
               evidence_rerank=True, rerank_llm=True):
        if not isinstance(user_input, str) or not user_input.strip():
            raise ValueError("Please supply a non-empty question.")
        if type(top_k) is not int or not 1 <= top_k <= 10:
            raise ValueError("top_k must be between 1 and 10.")
        if type(max_revisions) is not int or not 0 <= max_revisions <= 3:
            raise ValueError("max_revisions must be between 0 and 3.")
        result = {"answer": ABSTENTION, "status": "abstained", "released": False,
                  "claims": [], "retrieved_results": [], "evidence": [], "draft_answer": None,
                  "checks": [], "citation_audit": None, "evidence_review": None,
                  "readability": smog_estimate(ABSTENTION), "draft_readability": None,
                  "results": merge_evidence([])}
        stage, best_valid = "claim_extraction", None
        try:
            result["claims"] = extract_claims(user_input)
            if not result["claims"]:
                result["reason"] = "No medical claim or question was found."
                return result

            stage = "query_rewriting_and_retrieval"
            for claim in result["claims"]:
                queries = list(dict.fromkeys([claim] + rewrite_queries(claim)))
                retrieved = self.retriever.hybrid_search(queries, topic=topic, top_k=top_k)
                if topic is not None and not retrieved["ids"][0]:
                    retrieved = self.retriever.hybrid_search(queries, topic=None, top_k=top_k)
                result["retrieved_results"].append({"claim": claim, "queries": queries, "results": retrieved})
            results = merge_evidence(result["retrieved_results"])
            if evidence_rerank:
                results, review = rerank_evidence(user_input, results, use_llm=rerank_llm)
            else:
                review = {"status": "disabled", "decisions": []}
            evidence = evidence_package(results)
            result.update(results=results, evidence=evidence, evidence_review=review)
            if not evidence:
                result["reason"] = "No evidence matched the selected corpus or topic."
                return result

            stage = "generation"
            question = user_input + "\n\n" + evidence_instruction(evidence_mode_from_review(review))
            answer = answer_body(generate_answer(question, format_context(results), self.style_context))
            result["draft_answer"] = answer

            for attempt in range(max_revisions + 1):
                stage = "claim_verification"
                answer = normalize_numeric_citations(answer, evidence)
                try:
                    verification = verify_claims(answer, evidence, question=user_input)
                    repaired = repair_missing_citations(answer, verification, evidence)
                    if repaired != answer:
                        answer = repaired
                        verification = assess_claim_records(answer, evidence, verification["claims"])
                except ValueError as exc:
                    verification = {"passes": False, "claims": [], "issues": [str(exc)]}
                readability, formatting = smog_estimate(answer), format_check(answer)
                result["draft_readability"] = readability
                stage = "safety_review"
                try:
                    safety = safety_check(answer, user_input, evidence)
                except ValueError as exc:
                    safety = {"passes": False, "issues": [str(exc)]}
                citations = citation_audit(answer, evidence, verification)
                result["checks"].append({
                    "attempt": attempt, "draft": answer, "verification": verification,
                    "readability": readability, "readability_quality": readability_quality(answer),
                    "safety": safety, "formatting": formatting, "citation_audit": citations})
                if attempt:
                    result["checks"][-1]["readability_delta"] = readability_revision_delta(
                        result["checks"][-2]["readability"], readability)

                release_ok = (verification["passes"] and safety["passes"]
                              and formatting["passes"] and citations["passes"])
                if release_ok and (best_valid is None or (
                        readability["grade"] is not None
                        and readability["grade"] < best_valid["readability"]["grade"])):
                    best_valid = {"answer": answer, "readability": readability,
                                  "attempt": attempt, "citation_audit": citations}
                if release_ok and readability["target_met"]:
                    break
                if attempt < max_revisions:
                    stage = "revision"
                    try:
                        rv = dict(verification)
                        if not citations["passes"]:
                            rv["passes"] = False
                            rv["issues"] = list(verification["issues"]) + [
                                "Citation audit: " + i for i in citations["issues"]]
                        answer = answer_body(revise_answer(
                            question, answer, evidence, rv, readability, safety, formatting))
                    except ValueError as exc:
                        result["revision_error"] = str(exc)
                        break

            if best_valid is not None:
                score = best_valid["readability"]
                result.update(answer=append_source_links(best_valid["answer"], evidence),
                              released=True,
                              status="passed" if score["target_met"] else "readability_target_missed",
                              readability=score, citation_audit=best_valid["citation_audit"],
                              best_valid_attempt=best_valid["attempt"])
                if not score["target_met"]:
                    result["warning"] = "Estimated SMOG target not met; best verified draft retained."
                return result
            if result["checks"]:
                last = result["checks"][-1]
                result["reason"] = "Final checks failed: " + "; ".join(
                    last["verification"]["issues"] + last["safety"]["issues"]
                    + last["formatting"]["issues"] + last["citation_audit"]["issues"])
                result["failure_stage"] = "final_checks"
        except Exception as exc:
            result["reason"] = f"{stage} failed: {type(exc).__name__}: {exc}"
            result["failure_stage"] = stage
            result["exception_type"] = type(exc).__name__
        return result
