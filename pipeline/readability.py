"""SMOG estimation and NLP-guided revision targets."""
import math
import re
from collections import Counter

from .config import SMOG_TARGET
from .formatting import ANSWER_SECTIONS, answer_body

try:  # optional pronunciation dictionary; heuristic fallback otherwise
    import cmudict
    PRONUNCIATIONS = cmudict.dict()
except ImportError:
    PRONUNCIATIONS = {}


def prose_units(text):
    units = []
    headings = {title.lower() + ":" for _, title in ANSWER_SECTIONS}
    headings.update({"claim assessment:", "what the evidence says:", "important context:",
                     "evidence confidence:", "recommendation:"})
    for line in answer_body(text).splitlines():
        line = re.sub(r"^\s*(?:#{1,6}\s+|[-*]\s+|\d+[.)]\s+)", "", line).strip().replace("**", "")
        if not line or line.lower() in headings:
            continue
        units.extend(part.strip() for part in re.split(r"(?<=[.!?])\s+", line)
                     if re.search(r"[A-Za-z]", re.sub(r"\[Source \d+\]", "", part)))
    return units


def syllable_count(word):
    word = word.lower()
    if word in PRONUNCIATIONS:
        return max(sum(any(ch.isdigit() for ch in s) for s in p) for p in PRONUNCIATIONS[word])
    word = re.sub(r"[^a-z]", "", word)
    groups = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not word.endswith(("le", "ye")) and groups > 1:
        groups -= 1
    if word.endswith("ed") and not word.endswith(("ted", "ded")) and groups > 1:
        groups -= 1
    return max(1, groups)


def smog_budget(sentences, target=SMOG_TARGET):
    """Maximum long-word count for the short-sample SMOG formula."""
    if sentences <= 0 or target <= 3.1291:
        return 0
    return math.floor(((target - 3.1291) / 1.043) ** 2 * sentences / 30)


def smog_estimate(text):
    units = prose_units(text)
    long_words, feedback = Counter(), []
    for i, unit in enumerate(units, 1):
        clean = re.sub(r"https?://\S+|\[Source \d+\]", "", unit)
        words = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", clean)
        long = Counter(w.lower() for w in words if syllable_count(w) >= 3)
        long_words.update(long)
        feedback.append({"unit_id": i, "text": unit, "word_count": len(words),
                         "polysyllabic_words": sum(long.values()), "long_words": dict(long)})
    sentences, count = len(units), sum(long_words.values())
    grade = 1.043 * math.sqrt(30 * count / sentences) + 3.1291 if sentences else None
    target_met = grade is not None and grade <= SMOG_TARGET
    return {
        "grade": grade, "target_grade": SMOG_TARGET, "target_met": target_met,
        "passes": target_met, "sentences": sentences, "polysyllabic_words": count,
        "short_sample": sentences < 30,
        "interpretation": ("Short-sample estimate; small differences near the target may not be meaningful."
                           if sentences < 30 else "SMOG estimate; not proof of reader comprehension."),
        "syllable_method": "CMU dictionary + heuristic fallback" if PRONUNCIATIONS else "heuristic",
        "long_word_counts": dict(long_words.most_common()),
        "max_polysyllabic_words": smog_budget(sentences),
        "sentence_feedback": sorted(feedback, key=lambda r: (-r["polysyllabic_words"], -r["word_count"], r["unit_id"])),
    }


def readability_quality(text):
    report = smog_estimate(text)
    lengths = [r["word_count"] for r in report["sentence_feedback"]]
    budget = smog_budget(report["sentences"])
    return {
        "smog": report["grade"], "target_met": report["target_met"],
        "short_sample": report["short_sample"],
        "average_sentence_length": round(sum(lengths) / len(lengths), 2) if lengths else 0,
        "sentences_over_20_words": sum(n > 20 for n in lengths),
        "long_word_budget": budget,
        "long_words_over_budget": max(0, report["polysyllabic_words"] - budget),
    }


# Suggestions only; medical terms, uncertainty, doses and citations must stay accurate.
PLAIN_LANGUAGE_OPTIONS = {
    "especially": "in particular (only if needed)", "however": "but", "additionally": "also",
    "approximately": "about", "individuals": "people", "activities": "tasks",
    "utilize": "use", "utilization": "use", "demonstrate": "show",
    "indicate": "show or suggest (match the evidence)", "considered": "seen as",
    "medications": "medicines", "supplementation": "taking [named supplement] (if accurate)",
    "resistance": "weight (only in the phrase resistance training)",
    "significant": "keep if statistical meaning matters; otherwise explain result plainly",
    "beneficial": "helpful", "potentially": "may (if it keeps the same uncertainty)",
    "frequently": "often", "typically": "often or in most cases (check evidence)",
}


def nlp_revision_targets(readability, max_sentences=8, max_words=18):
    ranked = readability.get("sentence_feedback", [])
    selected = [r for r in ranked if r["polysyllabic_words"] or r["word_count"] > 20][:max_sentences]
    candidates = [{"word": w, "count": c, "possible_replacement": PLAIN_LANGUAGE_OPTIONS[w]}
                  for w, c in readability.get("long_word_counts", {}).items() if w in PLAIN_LANGUAGE_OPTIONS]
    candidates.sort(key=lambda r: -r["count"])
    budget = smog_budget(readability.get("sentences", 0))
    return {
        "current_smog": readability.get("grade"),
        "long_word_budget": budget,
        "long_words_over_budget": max(0, readability.get("polysyllabic_words", 0) - budget),
        "priority_sentences": selected,
        "possible_word_changes": candidates[:max_words],
        "instructions": [
            "Edit the priority sentences first; remove repeated ideas before shortening evidence.",
            "Aim to reduce long-word count toward the budget without inventing extra sentences.",
            "Keep one fact per short sentence, but do not split sentences just to game SMOG.",
            "Use word changes only when the medical meaning and certainty stay the same.",
            "Keep supplement names, doses, risks, caveats and citations where supported.",
            "Prefer common words and natural short sentences; do not add filler to game SMOG.",
            "If SMOG 8 conflicts with factual accuracy, preserve accuracy and report the miss.",
        ],
    }


def readability_revision_delta(before, after):
    a, b = before.get("grade"), after.get("grade")
    return {"before": a, "after": b,
            "improvement": round(a - b, 3) if a is not None and b is not None else None,
            "before_long_words": before.get("polysyllabic_words"),
            "after_long_words": after.get("polysyllabic_words")}


def readability_feedback(readability):
    return {"current_grade": readability["grade"], "target_grade": SMOG_TARGET,
            "target_met": readability.get("target_met", readability["passes"]),
            "long_word_count": readability["polysyllabic_words"],
            "sentence_count": readability["sentences"],
            "long_words": readability.get("long_word_counts", {}),
            "sentences_to_edit": [r for r in readability.get("sentence_feedback", [])
                                  if r["polysyllabic_words"] or r["word_count"] > 20],
            "short_sample": readability.get("short_sample", True),
            "instruction": "Replace unnecessary long words and simplify these explanations. "
                           "Do not delete supported health claims, essential terms, caveats or citations. "
                           "Do not add filler or split fragments merely to alter the score."}
