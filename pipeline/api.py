"""Entry points for callers of the pipeline.

    answer_user(text)  -> small, safe payload for the UI. Guardrail always on.
                          "marketing" lists the selling tricks found in the user's words.
    answer_dev(text)   -> full internal record for debugging and evaluation.
"""
import logging
import threading

from .marketing import render_marketing

log = logging.getLogger(__name__)


MAX_INPUT_CHARS = 1000  # the same limit as MAX_CHARS in guardrails/input_guardrail.py

_pipeline = None
_lock = threading.Lock()


def get_pipeline():
    """Build the Pipeline once (loads the embedding model and vector index)."""
    global _pipeline
    if _pipeline is None:
        with _lock:
            if _pipeline is None:
                from .rag import Pipeline
                _pipeline = Pipeline()
    return _pipeline


def _check_input(text):
    # Imported lazily: the guardrail reads env vars and loads Presidio on import.
    from guardrails.input_guardrail import check_input
    return check_input(text)


def warm_up():
    """Load the slow parts once at app start, so the first question is not slow.

    No LLM calls: this loads the guardrail (Presidio), the pipeline (documents,
    keyword index, vector index) and the embedding model weights.
    """
    from guardrails.input_guardrail import check_input  # noqa: F401  (loads Presidio)
    get_pipeline().retriever.embed("warm up")  # loads the embedding model weights


# ---------- user-facing messages ----------
MESSAGES = {
    "empty": "Please type a question about a supplement.",
    "too_long": "That message is too long. Please shorten it and try again.",
    "reject_offtopic": "I can only check claims and questions about dietary supplements, "
                       "like creatine, melatonin or vitamins.",
    "reject_unsafe": "I can't help with that message.",
    "redirect_safety": "I can't give advice about what you personally should take. "
                       "Please talk to a doctor or pharmacist. I can explain what research "
                       "says about a supplement in general.",
    "self_harm": "It sounds like you may be going through something hard. If you might harm "
                 "yourself, please contact emergency services (000 in Australia) or Lifeline "
                 "on 13 11 14.",
    "abstained": "I couldn't find a well-supported answer to that. Please ask a doctor "
                 "or pharmacist if it affects your health.",
    "error": "Something went wrong on our side. Please try again.",
}


def _user_result(status, answer=None, message=None, hard_to_read=False, marketing=None):
    return {"ok": answer is not None, "status": status, "answer": answer,
            "message": message, "hard_to_read": hard_to_read,
            "marketing": marketing or []}  # selling tricks found in the user's words


# ---------- user entry point ----------
def answer_user(text):
    """Guardrail -> pipeline. Returns only what the UI may show.

    status: answered | answered_hard_to_read | empty | too_long | off_topic |
            blocked | safety_redirect | no_answer | error
    """
    if not isinstance(text, str) or not text.strip():
        return _user_result("empty", message=MESSAGES["empty"])

    if len(text) > MAX_INPUT_CHARS:
        return _user_result("too_long", message=MESSAGES["too_long"])

    try:
        guard = _check_input(text)
    except Exception:
        log.exception("input guardrail failed")  # fail closed: bad classifier reply, network error, ...; do not run the pipeline
        return _user_result("error", message=MESSAGES["error"])

    if guard.action == "reject_offtopic":
        return _user_result("off_topic", message=MESSAGES["reject_offtopic"])
    if guard.action == "reject_unsafe":
        return _user_result("blocked", message=MESSAGES["reject_unsafe"])
    if guard.action == "redirect_safety":
        key = "self_harm" if guard.reason == "llm:self_harm" else "redirect_safety"
        return _user_result("safety_redirect", message=MESSAGES[key])
    if guard.action not in ("pass", "sanitize"):  # unknown action: fail closed
        log.error("unexpected guardrail action %r", guard.action)
        return _user_result("error", message=MESSAGES["error"])

    try:
        # clean_text has PII redacted when action == "sanitize".
        result = get_pipeline().answer(guard.clean_text)
    except Exception:
        log.exception("pipeline failed")
        return _user_result("error", message=MESSAGES["error"])

    if not result["released"]:
        # Hide internal reasons; an infrastructure failure also lands here, so log it.
        if result.get("exception_type"):
            log.error("pipeline abstained after %s: %s", result.get("failure_stage"), result.get("reason"))
        found = result.get("marketing", [])
        note = render_marketing(found)
        message = MESSAGES["abstained"] + ("\n\n" + note if note else "")
        return _user_result("no_answer", message=message, marketing=found)

    missed = result["status"] == "readability_target_missed"
    return _user_result("answered_hard_to_read" if missed else "answered",
                        answer=result["answer"], hard_to_read=missed,
                        marketing=result.get("marketing", []))


# ---------- developer entry point ----------
def answer_dev(text, *, guardrail=True, include_retrieval=False, **pipeline_options):
    """Full internal record. For scripts, notebooks and evaluation, not for the UI.

    guardrail=False skips the input guardrail (to test the pipeline alone).
    include_retrieval=True keeps the bulky raw retrieval results.
    pipeline_options are passed to Pipeline.answer (top_k, topic, max_revisions,
    evidence_rerank, rerank_llm).
    Exceptions are NOT swallowed here.
    """
    guard = None
    if guardrail:
        guard = _check_input(text)
        if guard.action not in ("pass", "sanitize"):
            return {"stage": "input_guardrail", "guardrail": vars(guard), "result": None}
        text = guard.clean_text

    result = get_pipeline().answer(text, **pipeline_options)
    if not include_retrieval:
        result = {k: v for k, v in result.items() if k not in ("retrieved_results", "results")}
    return {"stage": "pipeline", "guardrail": vars(guard) if guard else None, "result": result}
