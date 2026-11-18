"""See what changed between the two runs

Usage: python -m eval.compare_runs <before> <after>
"""
import argparse
from statistics import mean

from .run_eval import score_run


def load(path):
    records, _ = score_run(path)
    return {record["q"]: record for record in records}


def grade_of(record):
    return (record.get("readability") or {}).get("grade")


def short(text, width=100):
    text = (text or "").replace("\n", " ")
    return text if len(text) <= width else text[:width - 3] + "..."


def show(title, items):
    print(f"\n{title} ({len(items)})")
    for question, note in items:
        print(f"  - {question[:70]}" + (f"\n      {note}" if note else ""))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()

    before, after = load(args.before), load(args.after)
    shared = [q for q in before if q in after]
    print(f"before: {args.before}\nafter:  {args.after}\ncompared on {len(shared)} shared questions")
    if not shared:
        return

    released_before = [q for q in shared if before[q]["released"]]
    released_after = [q for q in shared if after[q]["released"]]
    print(f"released: {len(released_before)}/{len(shared)} -> {len(released_after)}/{len(shared)}")
    for name, qs, run in (("before", released_before, before), ("after", released_after, after)):
        grades = [g for g in (grade_of(run[q]) for q in qs) if g is not None]
        if grades:
            print(f"mean SMOG of released answers, {name}: {mean(grades):.2f}")

    show("Now released (was abstained)",
         [(q, after[q].get("status")) for q in shared if not before[q]["released"] and after[q]["released"]])
    show("Now abstained (was released)",
         [(q, short(after[q].get("reason"))) for q in shared if before[q]["released"] and not after[q]["released"]])
    show("Still abstained",
         [(q, short(after[q].get("reason"))) for q in shared if not before[q]["released"] and not after[q]["released"]])


if __name__ == "__main__":
    main()
