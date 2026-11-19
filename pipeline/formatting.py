"""Answer structure, citation helpers and source rendering (no LLM calls)."""
import re
from urllib.parse import quote, urlsplit, urlunsplit

ANSWER_SECTIONS = (
    ("short_answer", "Short answer"),
    ("evidence", "What the evidence shows"),
    ("meaning", "What this means for you"),
)

DISCLAIMER = ("This sums up studies. It is not medical advice. "
              "For your own health, ask a doctor.")

ABSTENTION = (
    "Short answer:\nI could not produce a supported answer that passed the checks.\n\n"
    "What the evidence shows:\nThe draft needs further review before it can be used.\n\n"
    "What this means for you:\nDo not use this draft to make choices about your care. "
    "If this affects your health or care, ask a doctor.\n\nSources:\nNo sources cited."
)


def render_sections(data):
    sections = data.get("sections")
    if not isinstance(sections, dict) or set(sections) != {k for k, _ in ANSWER_SECTIONS}:
        raise ValueError("Return sections with exactly short_answer, evidence, and meaning.")
    for key, value in sections.items():
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"Section {key} must contain non-empty text.")
        if re.search(r"https?://|(?im:^\s*(?:#{1,6}\s*)?(?:Sources|Links)\s*:)", value):
            raise ValueError("Section prose must not include source lists or URLs.")
        if any(re.search(rf"(?im)^\s*{re.escape(title)}\s*:", value) for _, title in ANSWER_SECTIONS):
            raise ValueError("Return prose only; code writes the headings.")
    return "\n\n".join(f"{title}:\n{sections[key].strip()}" for key, title in ANSWER_SECTIONS)


def answer_body(text):
    if not isinstance(text, str):
        raise ValueError("Expected answer text.")
    text = re.split(r"(?im)^\s*(?:#{1,6}\s*)?(?:Sources|Links)\s*:\s*", text)[0].strip()

    def canonical(match):
        value = match.group(1)
        if re.sub(r"Sources?|and|\d+|[,;\s&]+", "", value, flags=re.I):
            return match.group(0)
        return " ".join(f"[Source {i}]" for i in re.findall(r"\d+", value))
    text = re.sub(r"\[Sources?\s*([^\]\n]+)\]", canonical, text, flags=re.I)
    return re.sub(r"([.!?])[ \t]*(\[Source \d+\](?:[ \t]*\[Source \d+\])*)", r" \2\1", text)


def format_check(answer):
    text = answer_body(answer)
    headings = re.findall(r"(?m)^([^\n]+):\s*$", text)
    expected = [title for _, title in ANSWER_SECTIONS]
    issues = []
    if headings != expected:
        issues.append("Use exactly the three body headings in the required order.")
    else:
        parts = re.split(r"(?m)^(?:" + "|".join(re.escape(x) for x in expected) + r"):\s*\n", text)
        if parts[0].strip() or len(parts) != 4 or any(not p.strip() for p in parts[1:]):
            issues.append("Each section needs prose, with no preamble.")
    return {"passes": not issues, "issues": issues}


def remove_sentences(answer, sentences):
    """Delete each sentence from the answer and tidy the spaces it leaves behind."""
    for sentence in sentences:
        answer = answer.replace(sentence, "", 1)
    answer = re.sub(r"[ \t]{2,}", " ", answer)
    return re.sub(r"(?m)^[ \t]+|[ \t]+$", "", answer)


# Phrases that give a verdict instead of reporting what a study found.
VERDICT_PHRASES = ("is safe", "are safe", "likely safe", "is unsafe", "is dangerous",
                   "is effective", "does not cause", "was fine", "is seen as safe", "safe and fine",
                   "does not increase", "not linked to", "generally safe", "considered safe", "was safe",
                   "safe for")

# Phrases that cautions the user is not a verdict, so it is kept.
WARNING_MARKERS = ("not safe", "unsafe")

# A sentence that doubts or asks ("not known if it is safe") is not a verdict, so it is kept.
DOUBT_MARKERS = ("if ", "whether", "not known", "unclear", "not clear", "unknown")


def edit_sentences(answer, edit):
    """Call edit(sentence, is_opening) on every sentence; return None from it to delete one.

    is_opening is True for the first sentence of the whole answer, which names the supplement.
    """
    pieces = re.split(r"((?<=[.!?])\s+)", answer)
    out, opening_done = [], False
    for i in range(0, len(pieces), 2):
        chunk, gap = pieces[i], pieces[i + 1] if i + 1 < len(pieces) else ""
        heading, sentence = re.match(r"((?:[^\n]+:\n)?)(.*)", chunk, re.S).groups()
        new = edit(sentence, not opening_done)
        opening_done = True
        if new is None:
            # Drop only the sentence. Keep its heading, and keep the line break that
            # followed it, so the next heading does not join onto the previous line.
            out.append(heading + (gap if "\n" in gap else ""))
        else:
            out.append(heading + new + gap)
    text = "".join(out)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t]+\n", "\n", text)).strip()


def drop_verdict_sentences(answer):
    """Delete sentences that give a verdict. Keeps the answer unchanged if the result is not valid."""
    def edit(sentence, is_opening):
        text = sentence.lower()
        if (not is_opening and any(p in text for p in VERDICT_PHRASES)
            and not any(t in text for t in WARNING_MARKERS)
            and not any(m in text for m in DOUBT_MARKERS)):
            return None
        return sentence
    shorter = edit_sentences(answer, edit)
    return shorter if format_check(shorter)["passes"] else answer


def citation_ids(text):
    return {int(v) for v in re.findall(r"\[Source (\d+)\]", text)}


def normalize_numeric_citations(answer, evidence):
    """Convert only unambiguous existing numeric IDs ([1], [1, 2]); never invent citations."""
    known = {int(item["source_id"]) for item in evidence}

    def replace(match):
        numbers = [int(x) for x in re.findall(r"\d+", match.group(0))]
        if not numbers or not set(numbers) <= known:
            return match.group(0)
        return " ".join(f"[Source {i}]" for i in dict.fromkeys(numbers))
    return re.sub(r"\[\s*\d+(?:\s*[,;]\s*\d+)*\s*\]", replace, answer)


def normalize_source_url(url):
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme, parts.netloc, quote(parts.path, safe="/%:@"),
                       quote(parts.query, safe="=&%/:@+"), parts.fragment))


def insert_note(answer, note):
    """Put a note block just before the disclaimer, or before "Sources:" when there is no disclaimer."""
    if not note:
        return answer
    marker = DISCLAIMER if DISCLAIMER in answer else "Sources:"
    head, found, tail = answer.partition(marker)
    return head.rstrip() + "\n\n" + note + "\n\n" + found + tail


def append_source_links(answer, evidence):
    """After all checks, renumber citations per document/URL, show them as [1], [2] and append links.

    Inside the pipeline citations stay [Source N] so they can never be mistaken for other numbers.
    """
    body = answer_body(answer)
    by_id = {item["source_id"]: item for item in evidence}
    if citation_ids(body) - set(by_id):
        raise ValueError("Cannot append an unknown source.")
    seen, links, mapping = {}, [], {}
    for match in re.finditer(r"\[Source (\d+)\]", body):
        old = int(match.group(1))
        item = by_id[old]
        url = normalize_source_url(item.get("url", ""))
        key = url or str(item.get("document_id") or item.get("chunk_id") or old)
        if key not in seen:
            seen[key] = len(seen) + 1
            links.append(f"[{seen[key]}] --> {url}")
        mapping[old] = seen[key]

    def replace_group(match):
        ids = [mapping[int(v)] for v in re.findall(r"\[Source (\d+)\]", match.group())]
        return " ".join(f"[{n}]" for n in dict.fromkeys(ids))
    body = re.sub(r"\[Source \d+\](?:[ \t]+\[Source \d+\])*", replace_group, body)
    return body + "\n\n" + DISCLAIMER + "\n\nSources:\n" + ("\n".join(links) if links else "No sources cited.")
