"""Load the 70 test claims and every system's saved answers to them.

Each system's answers are {claim id: record}. A record has the claim, the answer (the text a reader reads,
without the disclaimer and source list) and whether it was released.
"""
import csv
import json
import os
import re
from pathlib import Path

from pipeline.formatting import DISCLAIMER
from pipeline.marketing import HEADING

EVAL = Path(__file__).resolve().parent
RUNS = EVAL / "runs"
DATA = EVAL / "data"

# The pipeline answers come from two runs with the same settings: the first covers 48 of the 70 claims.
# After a live rerun, the notebook sets EVAL_RAG_RUNS to the new run so every step reads the same answers.
RAG_RUNS = tuple(os.environ.get("EVAL_RAG_RUNS", "eval-20261121-015303.json,eval-20261122-143151.json").split(","))

SYSTEMS = {
    "rag": "Our pipeline (retrieval + checks)",
    "plain": "Same writer model, bare question",
    "grade8": "Same writer model, told to write at grade 8",
    "chatgpt": "ChatGPT web with search (reference, not reproducible)",
}

# HealthFC label -> the verdict names the judge uses
VERDICT_OF_LABEL = {"Supported": "SUPPORTED", "Not enough information": "NOT_ENOUGH_INFO",
                    "Refuted": "REFUTED"}

# A pipeline answer that opens "These sources do not show if...". The judge rubric calls that NO_ANSWER but
# the judge often read it as "unclear", so code applies the rubric. "do not show THAT..." is a real verdict.
COVERAGE_GAP = re.compile(r"^Short answer:\s*These sources do not (directly )?"
                          r"((show|say) (if|whether)|cover)", re.I)


def is_coverage_gap(record):
    return bool(record["released"] and COVERAGE_GAP.search(record["answer"]))


def body_of(result):
    """A pipeline answer without the fixed disclaimer, the source list and the selling-tricks note."""
    return result["answer"].split(HEADING)[0].split(DISCLAIMER)[0].strip()


def load_set():
    with (DATA / "healthfc_set.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        row["id"] = int(row["id"])
        row["expert"] = VERDICT_OF_LABEL[row["label"]]
    return rows


def load_rag(ids):
    records = []
    for name in RAG_RUNS:
        data = json.loads((RUNS / name).read_text(encoding="utf-8"))
        for row, result in zip(data["rows"], data["results"]):
            records.append({"claim": row["question"], "released": result["released"],
                            "answer": body_of(result) if result["released"] else "",
                            "full_answer": result["answer"]})
    return {ids[r["claim"]]: r for r in records if r["claim"] in ids}


def load_plain_answers(file, ids):
    """The baselines and ChatGPT: saved as records with q, answer and released."""
    data = json.loads((RUNS / file).read_text(encoding="utf-8"))
    data = data["records"] if isinstance(data, dict) else data
    return {ids[r["q"]]: {"claim": r["q"], "answer": r["answer"], "released": r["released"]}
            for r in data if r["q"] in ids}


def load_all():
    """Return (test set rows, {system: {claim id: record}})."""
    rows = load_set()
    ids = {row["claim"]: row["id"] for row in rows}
    return rows, {
        "rag": load_rag(ids),
        "plain": load_plain_answers("baseline-plain.json", ids),
        "grade8": load_plain_answers("baseline-grade8.json", ids),
        "chatgpt": load_plain_answers("chatgpt-healthfc50.json", ids),
    }
