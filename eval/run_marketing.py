"""Check the marketing scan on labelled ad texts, and on the real questions (which must find nothing).

Usage (from the project root):
    python -m eval.run_marketing
"""
import json
from pathlib import Path

from pipeline.marketing import find_tactics, render_marketing
from pipeline.formatting import VERDICT_PHRASES

CASES = Path(__file__).with_name("marketing_cases.jsonl")
QUESTIONS = Path(__file__).parent.parent / "pipeline" / "questions.txt"


def main():
    cases = [json.loads(line) for line in CASES.read_text(encoding="utf-8").splitlines() if line.strip()]
    missed = extra = exact = 0
    print("--- labelled texts")
    for case in cases:
        got = {item["tactic"] for item in find_tactics(case["text"])}
        want = set(case["expect"])
        missed += len(want - got)
        extra += len(got - want)
        exact += got == want
        if got != want:
            print(f"  missed={sorted(want - got)} extra={sorted(got - want)}  {case['text'][:70]}")
    print(f"exact match: {exact}/{len(cases)}   missed tactics: {missed}   extra tactics: {extra}")

    print("--- the real questions must find nothing")
    questions = [q.strip() for q in QUESTIONS.read_text(encoding="utf-8").splitlines() if q.strip()]
    flagged = [(q, find_tactics(q)) for q in questions if find_tactics(q)]
    for question, found in flagged:
        print(f"  flagged {[f['tactic'] for f in found]}: {question[:70]}")
    print(f"questions flagged: {len(flagged)}/{len(questions)}")

    print("--- the block never gives a verdict")
    block = render_marketing([f for case in cases for f in find_tactics(case["text"])]).lower()
    leaks = [p for p in VERDICT_PHRASES if p in block]
    print("verdict phrases in block:", leaks or "none")


if __name__ == "__main__":
    main()
