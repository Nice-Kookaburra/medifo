"""Baseline: ask the same questions to a plain LLM, with no retrieval and no checks.

Usage (from the project root; this calls the LLM, one call per question):
    python -m eval.baseline --limit 1        # try one question first
    python -m eval.baseline                  # all of eval/questions.txt

Saves eval/saved/baseline_plain.json in the same shape run_eval reads, so:
    python -m eval.run_eval eval/saved/baseline_plain.json eval/runs/eval-20261115-182832.json
"""
import argparse
import json
from pathlib import Path

from pipeline import config
from pipeline.llm import client

QUESTIONS = Path(__file__).with_name("questions.txt")
OUT = Path(__file__).with_name("saved") / "baseline_plain.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    questions = [q.strip() for q in QUESTIONS.read_text(encoding="utf-8").splitlines() if q.strip()]
    questions = questions[:args.limit]
    OUT.parent.mkdir(parents=True, exist_ok=True)  # eval/saved/ may not exist yet

    records = []
    for i, question in enumerate(questions, 1):
        reply = client().chat.completions.create(
            model=config.LLM_MODEL,
            messages=[{"role": "user", "content": question}],
            temperature=0,
            max_tokens=1000,
        )
        answer = (reply.choices[0].message.content or "").strip()
        records.append({"q": question, "answer": answer, "released": True})
        OUT.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{i}/{len(questions)} done")
    print("Saved:", OUT)


if __name__ == "__main__":
    main()
