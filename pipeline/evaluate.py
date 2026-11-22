"""Batch evaluation and summary statistics."""
import json
import subprocess
import time
from statistics import mean

from . import config


def summarise(questions, results):
    rows = []
    for q, r in zip(questions, results):
        checks = r.get("checks", [])
        rows.append({
            "question": q, "status": r["status"], "released": r["released"],
            "released_smog": r["readability"]["grade"] if r["released"] else None,
            "initial_smog": checks[0]["readability"]["grade"] if checks else None,
            "attempts": len(checks), "best_valid_attempt": r.get("best_valid_attempt"),
            "retrieved_chunks": len(r.get("evidence", [])),
            "failure_stage": r.get("failure_stage"), "reason": r.get("reason"),
        })
    released = [x for x in rows if x["released"]]
    met = [x for x in released if x["released_smog"] <= config.SMOG_TARGET]
    pct = lambda a, b: round(100 * a / b, 2) if b else 0
    avg = lambda vals: round(mean(vals), 2) if vals else None
    summary = {
        "total_questions": len(rows), "released": len(released),
        "release_rate_pct": pct(len(released), len(rows)),
        "abstained": len(rows) - len(released),
        "smog_target_met": len(met), "smog_success_among_released_pct": pct(len(met), len(released)),
        "mean_released_smog": avg([x["released_smog"] for x in released]),
        "mean_initial_smog": avg([x["initial_smog"] for x in rows if x["initial_smog"] is not None]),
        "mean_attempts": avg([x["attempts"] for x in rows]),
    }
    return rows, summary


def run_settings(options, questions_file=None):
    """How this run was made. It is saved inside the run file so the run can be repeated."""
    def git(*args):
        try:
            return subprocess.run(["git", *args], cwd=config.PROJECT_ROOT, capture_output=True,
                                  text=True, timeout=10).stdout.strip()
        except Exception:
            return None
    return {
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "llm_model": config.LLM_MODEL,
        "check_model": config.CHECK_MODEL,
        "embedding_model": config.EMBEDDING_MODEL,
        "smog_target": config.SMOG_TARGET,
        "smog_ceiling": config.SMOG_CEILING,
        "pipeline_options": options,
        "questions_file": str(questions_file) if questions_file else None,
        "git_commit": git("rev-parse", "--short", "HEAD"),
        "git_has_uncommitted_changes": bool(git("status", "--porcelain")),
    }


def save_run(path, questions, results, settings=None):
    """Write everything finished so far, so a crash never loses paid results."""
    rows, summary = summarise(questions[:len(results)], results)
    # retrieved_results hold bulky raw Chroma-shaped dicts; keep the compact record.
    slim = [{k: v for k, v in r.items() if k not in ("retrieved_results", "results")} for r in results]
    payload = {"summary": summary, "rows": rows, "results": slim}
    if settings is not None:
        payload = {"settings": settings, **payload}
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return summary


def run_evaluation(pipeline, questions, out_dir=config.OUTPUT_DIR, questions_file=None, **kwargs):
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"eval-{time.strftime('%Y%m%d-%H%M%S')}.json"
    settings = run_settings(kwargs, questions_file)
    results = []
    for i, q in enumerate(questions, 1):
        print(f"[{i}/{len(questions)}] {q}", flush=True)
        try:
            r = pipeline.answer(q, **kwargs)
        except Exception as exc:  # one bad question must not lose the others
            r = failed_result(exc)
        results.append(r)
        smog = r["readability"]["grade"]
        print(f"    {r['status']}  SMOG={smog:.2f}" if r["released"] and smog else f"    {r['status']}", flush=True)
        save_run(path, questions, results, settings)  # saved after every question
    summary = save_run(path, questions, results, settings)
    return summary, path


def failed_result(exc):
    """A result for a question that crashed outside the pipeline's own error handling."""
    from .rag import new_result
    result = new_result()
    result.update(reason=f"{type(exc).__name__}: {exc}", failure_stage="evaluation",
                  exception_type=type(exc).__name__)
    return result
