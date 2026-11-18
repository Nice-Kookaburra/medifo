"""Run the checks over saved runs and print one table.

Usage (from the project root):
    python -m eval.run_eval eval/runs/eval-20261114-144358.json eval/runs/eval-20261115-182832.json
    python -m eval.run_eval eval/runs/eval-20261115-182832.json --details

Give one file to score it, or several to compare them side by side.
Checks run on released answers only. Abstained answers just count in "released".
"""
import argparse
import json
from pathlib import Path

from .checks import CHECKS


def score_run(path):
    """Return (records, results): results[i] is the list of check results for released record i."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):  # written by `python -m pipeline eval`: questions are in "rows"
        records = [{**result, "q": row["question"]} for row, result in zip(data["rows"], data["results"])]
    else:                       # a plain list of records (eval/saved)
        records = data
    released = [r for r in records if r["released"]]
    results = [(r["q"], [check(r) for check in CHECKS]) for r in released]
    return records, results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+")
    parser.add_argument("--details", action="store_true", help="list every failed check")
    args = parser.parse_args()

    scored = {Path(p).stem: score_run(p) for p in args.runs}
    names = list(scored)

    print(f"{'':26}" + "".join(f"{n[:16]:>18}" for n in names))
    row = f"{'released':26}"
    for records, results in scored.values():
        row += f"{f'{len(results)}/{len(records)}':>18}"
    print(row)
    for i, check in enumerate(CHECKS):
        row = f"{check.__name__:26}"
        for _, results in scored.values():
            passed = sum(checks[i].passed for _, checks in results)
            row += f"{f'{passed}/{len(results)}':>18}"
        print(row)

    if args.details:
        for name, (_, results) in scored.items():
            print(f"\n--- failures in {name}")
            for question, checks in results:
                for result in checks:
                    if not result.passed:
                        print(f"{result.name:24} {result.detail:40} {question[:60]}")


if __name__ == "__main__":
    main()
