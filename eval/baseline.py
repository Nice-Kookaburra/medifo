"""Baselines: the same writer model as the pipeline, with no retrieval and no checks.

Usage: python -m eval.baseline --style plain|grade8

  plain   the bare question
  grade8  the question plus an instruction to write at grade 8 or below

Answers every claim in data/questions.txt and saves runs/baseline-<style>.json (one LLM call per claim).
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pipeline import config
from pipeline.evaluate import run_settings
from pipeline.llm import client

QUESTIONS = Path(__file__).parent / "data" / "questions.txt"
RUNS = Path(__file__).parent / "runs"

GRADE8_PROMPT = (
    "You answer questions about dietary supplements for young adults. Say what the research "
    "shows. Write in plain English at or below a grade 8 reading level (SMOG grade 8): short "
    "sentences and everyday words. Keep the answer under 150 words."
)


def ask(question, style):
    try:
        return _ask(question, style)
    except Exception as exc:  # keep the other answers; a failed one is saved as not released
        print(f"failed: {type(exc).__name__}: {question[:60]}")
        return ""


def _ask(question, style):
    messages = [{"role": "user", "content": question}]
    if style == "grade8":
        messages.insert(0, {"role": "system", "content": GRADE8_PROMPT})
    reply = client().chat.completions.create(
        model=config.LLM_MODEL, messages=messages, temperature=0, max_tokens=1000)
    return (reply.choices[0].message.content or "").strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--style", choices=["plain", "grade8"], required=True)
    args = parser.parse_args()

    questions = [q.strip() for q in QUESTIONS.read_text(encoding="utf-8").splitlines() if q.strip()]
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(lambda q: ask(q, args.style), questions))

    settings = run_settings({"baseline_style": args.style}, QUESTIONS.relative_to(config.PROJECT_ROOT))
    records = [{"q": q, "answer": a, "released": bool(a)} for q, a in zip(questions, answers)]
    out = RUNS / f"baseline-{args.style}.json"
    out.write_text(json.dumps({"settings": settings, "records": records}, indent=2, ensure_ascii=False),
                   encoding="utf-8")
    print("Saved:", out)


if __name__ == "__main__":
    main()
