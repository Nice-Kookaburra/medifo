"""Score check_input against the labelled CSV.

Usage: python -m eval.run_guardrail

"""

import csv
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from guardrails.input_guardrail import check_input

DEFAULT_CSV = Path(__file__).with_name("guardrail_inputs.csv")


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
    with ThreadPoolExecutor(20) as pool:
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
    with open(DEFAULT_CSV, newline="") as f:
        rows = list(csv.DictReader(f))
    evaluate(rows)


if __name__ == "__main__":
    main()
