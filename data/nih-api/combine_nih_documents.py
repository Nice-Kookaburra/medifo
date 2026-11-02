
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def remove_segment(title):
    """Remove a trailing segment label from a document title."""
    return re.sub(
        r"\s*[-–—_:]?\s*\(?segment\s*[-_#]?\s*\d+\)?\s*$",
        "",
        title,
        flags=re.IGNORECASE
    ).strip()


def canonical_url(url):
    parts = urlsplit(url.strip())
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))

    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        query,
        ""
    ))


def combine_documents(documents):
    grouped = defaultdict(list)

    for doc in documents:
        if not isinstance(doc, dict):
            raise ValueError("Every record must be a JSON object.")

        title = remove_segment(doc.get("title", ""))
        url = canonical_url(doc.get("url", ""))

        if not url:
            raise ValueError(f"Missing URL for {doc.get('id')}")

        key = (
            doc.get("source", "").strip().lower(),
            url,
            title.lower()
        )

        grouped[key].append(doc)

    combined = []

    for index, segments in enumerate(grouped.values(), start=1):
        first = segments[0]

        text = "\n\n".join(
            doc["text"].strip()
            for doc in segments
            if isinstance(doc.get("text"), str)
            and doc["text"].strip()
        )

        combined.append({
            "id": f"supplement_{index:05d}",
            "title": remove_segment(first.get("title", "")),
            "source": first.get("source", ""),
            "url": first.get("url", ""),
            "topic": first.get("topic", ""),
            "text": text
        })

    return combined


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        type=Path,
        default=Path("supplement_documents.json")
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("supplement_documents_combined.json")
    )
    args = parser.parse_args()

    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output paths must differ.")

    with args.input.open("r", encoding="utf-8") as f:
        documents = json.load(f)

    if not isinstance(documents, list):
        raise ValueError("Expected a JSON list.")

    combined = combine_documents(documents)

    args.output.parent.mkdir(parents=True, exist_ok=True)

    with args.output.open("w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2, ensure_ascii=False)

    print(f"Original records: {len(documents)}")
    print(f"Combined documents: {len(combined)}")
    print(f"Records merged: {len(documents) - len(combined)}")
    print(f"Saved to: {args.output}")


if __name__ == "__main__":
    main()
