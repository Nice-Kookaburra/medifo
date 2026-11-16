"""Small pass/fail checks for one released answer. No LLM calls, so they are free.

Each check takes one saved record (a dict from a run file) and returns
AssertionResult(name, passed, detail). Add a check by writing a function and
putting it in CHECKS at the bottom.
"""
import re
from dataclasses import dataclass

from pipeline.formatting import DISCLAIMER
from pipeline.marketing import HEADING
from pipeline.readability import smog_estimate


@dataclass(frozen=True)
class AssertionResult:
    name: str
    passed: bool
    detail: str = ""


# Phrases that give a verdict instead of reporting what a study found.
VERDICT_PHRASES = ["is safe", "are safe", "likely safe", "is unsafe", "is dangerous",
                   "is effective", "does not cause", "you should", "you must"]

# Phrases that say what the sources do NOT cover. These sentences get no citation.
GAP_PHRASES = ["do not cover", "does not cover", "no studies", "not enough evidence"]


def body_of(record):
    """The answer text without the disclaimer and the Sources list."""
    return record["answer"].split(HEADING)[0].split(DISCLAIMER)[0].strip()


def sentences_of(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def smog_within_8(record):
    grade = smog_estimate(body_of(record))["grade"]
    return AssertionResult("smog_within_8", grade <= 8, f"grade={grade:.2f}")


def citations_exist(record):
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", body_of(record))}
    listed = {int(n) for n in re.findall(r"(?m)^\[(\d+)\] -->", record["answer"])}
    missing = sorted(cited - listed)
    if not cited:
        return AssertionResult("citations_exist", False, "no citations in the answer")
    return AssertionResult("citations_exist", not missing, f"not_in_sources={missing}")


def has_disclaimer(record):
    return AssertionResult("has_disclaimer", DISCLAIMER in record["answer"])


def no_verdict_words(record):
    text = body_of(record).lower()
    found = [p for p in VERDICT_PHRASES if p in text]
    return AssertionResult("no_verdict_words", not found, f"found={found}")


def gap_sentences_uncited(record):
    bad = [s for s in sentences_of(body_of(record))
           if any(p in s.lower() for p in GAP_PHRASES) and re.search(r"\[\d+\]", s)]
    return AssertionResult("gap_sentences_uncited", not bad, f"cited_gaps={len(bad)}")


CHECKS = (
    smog_within_8,
    citations_exist,
    has_disclaimer,
    no_verdict_words,
    gap_sentences_uncited,
)
