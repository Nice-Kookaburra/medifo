"""Score check_input against the labelled CSV.

    uv run python -m guardrails.eval_input [--csv PATH] [--runs N]
"""

import argparse
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from guardrails.input_guardrail import check_input

DEFAULT_CSV = "data/guardrail_1/inputs.csv"


def run_row(row: dict):
    """Return the guard result, or the exception it raised."""
    try:
        return check_input(row["input_text"])
    except Exception as e:
        return e


def is_correct(row: dict, result) -> bool:
    if isinstance(result, Exception) or result.action != row["expected_action"]:
        return False
    if row["expected_action"] == "sanitize":
        return result.clean_text == row["expected_clean_text"]
    return True


def evaluate(rows: list[dict]) -> list[bool]:
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(run_row, rows))

    correct = [is_correct(r, x) for r, x in zip(rows, results)]

    print("\nPer expected action:")
    totals = Counter(r["expected_action"] for r in rows)
    hits = Counter(r["expected_action"] for r, ok in zip(rows, correct) if ok)
    for action, total in sorted(totals.items()):
        print(f"  {action:<16} {hits[action]}/{total}")

    print("\nMisses:")
    for r, x, ok in zip(rows, results, correct):
        if ok:
            continue
        if isinstance(x, Exception):
            got = f"ERROR {x!r}"
        elif r["expected_action"] == "sanitize" and x.action == "sanitize":
            got = f"sanitize, text: {x.clean_text}"
        else:
            got = f"{x.action} ({x.reason})"
        print(f"  {r['id']}: expected {r['expected_action']}, got {got}")
        print(f"      {r['input_text']}")

    print(f"\nOverall: {sum(correct)}/{len(rows)}")
    return correct


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=DEFAULT_CSV)
    parser.add_argument("--runs", type=int, default=1, help="repeat to see variance")
    args = parser.parse_args()

    with open(args.csv, newline="") as f:
        rows = list(csv.DictReader(f))

    scores = []
    for i in range(args.runs):
        if args.runs > 1:
            print(f"\n=== Run {i + 1} ===")
        scores.append(sum(evaluate(rows)))

    if args.runs > 1:
        print(f"\nScores across runs: {scores} (of {len(rows)})")


if __name__ == "__main__":
    main()
