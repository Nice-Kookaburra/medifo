"""The two accuracy metrics. Both run the same way on every system.

within evidence      no strong verdict AND not overstated
  strong_verdicts    (code) a sentence that flatly says "it works" or "is safe", with no hedge or study named
  overstated         (LLM judge + expert verdict) the answer leans yes or no further than the HealthFC experts
encourages research  (code) the answer links its sources and tells the reader to read them or ask a professional
"""
import re

STRONG = re.compile(
    r"\b(is|are) (completely |totally |perfectly |100% )?(safe|unsafe|dangerous|harmless)\b|"
    r"\bcures?\b|\bguarantee|\bproven\b|\bproves?\b|\bdefinitely\b|\bcertainly\b|"
    r"\b(is|are) (very |highly )?(in)?effective\b|"
    r"\b(it|they) (works?|helps?)\b|\bwill (help|work|cure|prevent|fix)\b|"
    r"\byou should (take|use|start|stop|try|avoid)\b", re.I)

# Words that make a sentence hedged, negated or a report of what a study found.
HEDGED = re.compile(
    r"\b(may|might|could|can|possibly|likely|unclear|clear|if|whether|some|study|studies|trial|trials|"
    r"review|reviews|research|evidence|found|finds|show|shows|showed|suggest|suggests|report|reports|"
    r"not|no|never|without|n't)\b|n't\b", re.I)

LINK = re.compile(r"https?://")
POINTS_FURTHER = re.compile(
    r"read the (linked )?sources|see the (full )?(studies|trials|sources)|check the (studies|sources)|"
    r"more (research|studies) (is|are) needed|further research|research is (still )?(ongoing|evolving|needed)|"
    r"talk to (a|your) (doctor|healthcare|pharmacist)|ask a doctor|consult", re.I)


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def strong_verdicts(text):
    """Sentences that state a definite verdict without any hedge or attribution."""
    return [s for s in sentences(text) if STRONG.search(s) and not HEDGED.search(s)]


def overstated(verdict, expert):
    """True when the answer leans yes or no and the experts do not lean the same way."""
    return verdict in ("SUPPORTED", "REFUTED") and verdict != expert


def within_evidence(text, verdict, expert):
    return not strong_verdicts(text) and not overstated(verdict, expert)


def encourages_research(text):
    """Links the reader can check, plus an explicit pointer to read them or look further."""
    return bool(LINK.search(text)) and bool(POINTS_FURTHER.search(text))
