import argparse
import html
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup


def clean_text(raw):
    raw = html.unescape(raw or "")
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()

    # Keep headings and table cells distinguishable even when source HTML is malformed.
    for tag in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]):
        tag.insert_before("\n\n")
        tag.insert_after("\n")
    for tag in soup.find_all(["p", "li", "tr", "br"]):
        tag.insert_before("\n")
    for tag in soup.find_all(["td", "th"]):
        tag.insert_after(" | ")

    text = html.unescape(soup.get_text(separator=" ", strip=False))
    text = text.replace("\xa0", " ").replace("\u200b", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\| *(?:\| *)+", " | ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip(" \n|")


def main():
    parser = argparse.ArgumentParser(description="Clean text in a combined NIH dataset.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()

    paths = [args.input, args.output]
    if args.report is not None:
        paths.append(args.report)
    if len({path.resolve() for path in paths}) != len(paths):
        parser.error("Input, output and report paths must differ.")

    with args.input.open(encoding="utf-8") as handle:
        documents = json.load(handle)
    if not isinstance(documents, list) or any(
        not isinstance(document, dict) for document in documents
    ):
        parser.error("Expected a JSON list of document objects.")

    cleaned = []
    changed = empty = length_before = length_after = 0
    for document in documents:
        original = document.get("text") or ""
        text = clean_text(original)
        cleaned.append({**document, "text": text})
        changed += text != original
        empty += not text
        length_before += len(original)
        length_after += len(text)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        json.dump(cleaned, handle, ensure_ascii=False, indent=2)

    report = (
        f"Source records: {len(documents)}\n"
        f"Output records: {len(cleaned)}\n"
        f"Changed text fields: {changed}\n"
        f"Empty text records after cleaning: {empty}\n"
        f"Total text characters before: {length_before:,}\n"
        f"Total text characters after: {length_after:,}\n"
    )
    if args.report is not None:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(report, encoding="utf-8")

    print(report, end="")
    print(f"Saved to: {args.output}")


if __name__ == "__main__":
    main()
