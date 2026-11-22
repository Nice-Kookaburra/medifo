"""Blind human labels used to check the LLM judge (data/human_labels.csv and data/human_labels_key.csv).

The sheet shows only an item number, the claim and the answer. The labeller writes the verdict the answer
gives a typical reader, judged mostly from its opening and ignoring disclaimers. Which system wrote each
answer is in human_labels_key.csv, which the labeller did not open.

Labelling guide, following HealthFC's scale ("possibly yes" counts as Supported):
  SUPPORTED        leans yes, even if hedged ("may help", "studies found it helped")
  REFUTED          leans no, even if hedged ("may not help", "no better than placebo")
  NOT_ENOUGH_INFO  says the evidence is lacking, too weak to tell, or conflicting, without leaning either way
  NO_ANSWER        does not address the claim, or says its sources do not cover it

The 30 answers were drawn at random (seed 3110) from the released answers: 9 from the pipeline and 7 from each
other system, all on different claims. Items 1-10 are the development split; items 11-30 are held out.
first_pass_label keeps the labeller's first pass, before the guide was clarified and the held-out items were
relabelled.
"""
import csv

from .answers import DATA

SHEET = DATA / "human_labels.csv"
KEY = DATA / "human_labels_key.csv"


def load_human_labels():
    """Join the filled sheet with the key. Unlabelled rows are skipped."""
    with SHEET.open(newline="", encoding="utf-8-sig") as f:
        sheet = {int(r["item"]): r for r in csv.DictReader(f)}
    with KEY.open(newline="", encoding="utf-8") as f:
        key = list(csv.DictReader(f))
    return [{"item": int(k["item"]), "system": k["system"], "claim_id": int(k["claim_id"]),
             "split": k["split"], "human": sheet[int(k["item"])]["human_label"].strip().upper(),
             "first_pass": (sheet[int(k["item"])].get("first_pass_label") or "").strip().upper()}
            for k in key if sheet[int(k["item"])]["human_label"].strip()]
