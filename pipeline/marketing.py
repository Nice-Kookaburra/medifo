"""How a claim is sold: name the selling tricks in the user's text. No LLM, no verdict.

The pipeline checks IF the evidence supports a claim. This file does a different
job: it looks at the WORDS of the text the user pasted (an ad, a post) and names
any selling trick it uses, such as "Rush" or "Paid post". For each trick it quotes
the exact words and gives one question the reader can ask.

It never says a claim is true or false. It only points at the wording.

    find_tactics(text)        -> list of tricks found, each with the quote
    render_marketing(found)   -> the text block added to the answer ("" if none)

To add a trick, add one entry to TACTICS: a key, a name, some phrases, one question.
"""
import re

HEADING = "How this claim is sold:"

# Each trick: (key, name, phrases that signal it, a question the reader can ask).
# Phrases are regular expressions, matched without caring about capital letters.
TACTICS = [
    ("big_promise", "Big promise", [
        r"miracle", r"guaranteed?", r"breakthrough", r"cures?\b", r"cured\b",
        r"100% (?:effective|natural|guaranteed|works)", r"instant(?:ly)? (?:relief|results?|fix)",
        r"works every time", r"melts? (?:fat|away)", r"reverses? (?:ageing|aging)",
        r"lose \d+ ?(?:kg|kilos?|lbs?|pounds?) in",
    ], "Which study shows this?"),

    ("no_risk", "No risk", [
        r"no side[- ]effects?", r"zero side[- ]effects?", r"side[- ]effect[- ]free",
        r"no (?:adverse|bad|negative|harmful) (?:side[- ])?effects?",
        r"(?:totally|completely|perfectly|100%) safe", r"safe for everyone", r"risk[- ]free",
        r"natural(?:ly)? (?:so|and) safe", r"because it'?s natural",
    ], "Does a source list any side effects?"),

    ("rush", "Rush", [
        r"limited (?:time|stock|offer|supply)", r"only (?:today|\d+ left)", r"selling out",
        r"last chance", r"act now", r"hurry", r"while (?:stocks|supplies) last",
        r"don'?t miss out", r"ends (?:today|tonight|soon)", r"\d+% off",
    ], "Would it still be worth it next week?"),

    ("expert_badge", "Vague proof", [
        r"doctor[- ](?:approved|recommended)", r"clinically (?:proven|tested)",
        r"scientifically (?:proven|tested)", r"studies (?:show|prove)", r"proven to\b",
        r"research (?:has )?(?:shown|shows|proves?)", r"peer[- ]reviewed (?:studies|research)",
        r"(?:one of )?the most (?:researched|studied)",
        r"scientists (?:say|agree|prove)", r"experts (?:say|agree)",
        r"(?:dermatologist|nutritionist|pharmacist)[- ]recommended",
    ], "Which doctor or study? Can you find it yourself?"),

    ("story", "Personal story", [
        r"changed my life", r"life[- ]changing", r"game[- ]changer", r"before and after",
        r"\bi lost \d+", r"i tried it (?:for|and)", r"i can'?t live without",
        r"my (?:daily )?(?:essential|must[- ]have|go[- ]to)\b",
    ], "Is one person's story proof for you?"),

    ("treats_disease", "Treats an illness", [
        r"(?:treats?|cures?|prevents?|heals?|reverses?|fights?) (?:your |the )?"
        r"(?:cancer|diabetes|depression|anxiety|adhd|arthritis|covid|alzheimer'?s|"
        r"heart disease|high blood pressure|insomnia|ibs|eczema|migraines?)",
    ], "Which study tested it for this illness, in people?"),

    ("secret", "Secret they hide", [
        r"doctors? (?:don'?t|do not|won'?t) (?:want|tell)", r"big pharma",
        r"what (?:they|doctors) (?:don'?t|won'?t) tell you", r"they don'?t want you",
        r"banned by", r"suppressed", r"hidden cure",
    ], "Can you find the study yourself?"),

    ("paid_post", "Paid post", [
        r"use code\b", r"(?:promo|discount|coupon) code", r"link in (?:my )?bio",
        r"(?<!\w)#ad\b", r"(?<!\w)#sponsored", r"\bsponsored\b", r"\baffiliate\b",
        r"paid partnership", r"swipe up", r"brand ambassador",
    ], "Does the poster earn money if you buy?"),
]

# A sentence that starts like this is the user asking about a claim, not selling one.
QUESTION_WORDS = ("does", "do", "is", "are", "can", "could", "will", "would", "should",
                  "how", "what", "why", "which", "who", "when", "has", "have")

MAX_SHOWN = 5


def sentences_to_scan(text):
    """Split the text into sentences and leave out the ones that are plain questions."""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]
    return [s for s in sentences
            if s.split()[0].lower().strip("\"'(") not in QUESTION_WORDS
            or re.match(r"what (?:they|doctors) ", s, re.IGNORECASE)]  # a slogan, not a question


def find_tactics(text):
    """Return one entry per trick found: {"tactic", "name", "quote", "question"}."""
    if not isinstance(text, str):
        return []
    sentences = sentences_to_scan(text)
    found = []
    for key, name, phrases, question in TACTICS:
        match = next((m for s in sentences for p in phrases
                      if (m := re.search(p, s, re.IGNORECASE))), None)
        if match:
            found.append({"tactic": key, "name": name, "quote": match.group(0), "question": question})
    return found


def render_marketing(found):
    """The block added to the answer. Empty text when nothing was found."""
    if not found:
        return ""
    lines = [HEADING]
    lines += [f'- {item["name"]}: "{item["quote"]}". Ask: {item["question"]}' for item in found[:MAX_SHOWN]]
    lines.append("This looks at the wording only. It does not say if the claim is true. "
                 "Tip: search the claim away from the seller's page.")
    return "\n".join(lines)
