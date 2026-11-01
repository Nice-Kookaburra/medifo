
import argparse
import json
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit, urlunsplit, urlencode


def canonical_url(url):
    """Normalise URL formatting without removing document identifiers."""
    parts = urlsplit(url.strip())

    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))

    return urlunsplit((
        parts.scheme.lower(),
        parts.netloc.lower(),
        parts.path.rstrip("/"),
        query,
        ""
    ))


def document_key(doc):
    """Identify the original document, not its individual segments."""
    return (
        doc.get("source", "").strip().lower(),
        canonical_url(doc.get("url", "")),
        doc.get("title", "").strip().lower(),
    )


def combine_documents(documents):
    groups = defaultdict(list)

    for doc in documents:
        if not isinstance(doc, dict):
            raise ValueError("Every document must be a JSON object.")

        if not doc.get("url"):
            raise ValueError(f"Document {doc.get('id')} has no URL.")

        groups[document_key(doc)].append(doc)

    combined = []

    for index, segments in enumerate(groups.values(), start=1):
        first = segments[0]

        # Preserve the original order from the input JSON.
        texts = [
            segment["text"].strip()
            for segment in segments
            if isinstance(segment.get("text"), str)
            and segment["text"].strip()
        ]

        combined.append({
            "id": f"supplement_{index:05d}",
            "title": first.get("title", ""),
            "source": first.get("source", ""),
            "url": first.get("url", ""),
            "topic": first.get("topic", ""),
            "text": "\n\n".join(texts),
        })

    return combined


def main():
    parser = argparse.ArgumentParser(
        description="Combine NIH API segments into original documents."
    )

    parser.add_argument(
        "--input",
        type=Path,
        default=Path("supplement_documents.json"),
        help="Path to the original JSON dataset."
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=Path("supplement_documents_combined.json"),
        help="Path for the combined JSON dataset."
    )

    args = parser.parse_args()

    if args.input.resolve() == args.output.resolve():
        parser.error("Input and output must be different files.")

    with args.input.open("r", encoding="utf-8") as f:
        documents = json.load(f)

    if not isinstance(documents, list):
        raise ValueError("Expected a JSON list of documents.")

    combined = combine_documents(documents)

    args.output.parent.mkdir(parents=True, exist_ok=True)

    with args.output.open("w", encoding="utf-8") as f:
        json.dump(combined, f, indent=2, ensure_ascii=False)

    print(f"Original records: {len(documents)}")
    print(f"Combined documents: {len(combined)}")
    print(f"Segments merged: {len(documents) - len(combined)}")
    print(f"Output saved to: {args.output}")


if __name__ == "__main__":
    main()
