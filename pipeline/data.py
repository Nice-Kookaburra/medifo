"""Stage 1: load, clean and chunk the supplement corpus."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path

from . import config


class PlainTextParser(HTMLParser):
    """Extract readable text from the HTML fragments in the NIH dataset."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clean_document_text(text):
    parser = PlainTextParser()
    parser.feed(text)
    parser.close()
    return re.sub(r"\s+", " ", " ".join(parser.parts)).strip()


NIH_FACTSHEET_HEADER = re.compile(
    r"^\s*\d+\s+en\s+\d{4}-\d{2}-\d{2}\s+(https://ods\.od\.nih\.gov(?::443)?/factsheets/[^\s<]+)",
    re.IGNORECASE,
)


def strip_nih_header(record):
    """Remove NIH API export metadata; preserve original API URL for provenance."""
    record = dict(record)
    match = NIH_FACTSHEET_HEADER.match(record.get("text", ""))
    if match and ("nih" in record.get("source", "").lower() or "ods.od.nih.gov" in record.get("url", "")):
        record["api_url"] = record["url"]
        record["url"] = match.group(1).replace(":443", "")
        record["text"] = record["text"][match.end():].lstrip()
    return record


def load_documents(paths=config.DATASET_PATHS):
    documents, seen_ids = [], set()
    required = ("id", "title", "source", "url", "text")
    for path in paths:
        with Path(path).open(encoding="utf-8") as handle:
            records = json.load(handle)
        if not isinstance(records, list):
            raise ValueError(f"{path}: expected a JSON list of documents.")
        for index, record in enumerate(records):
            if not isinstance(record, dict) or any(
                not isinstance(record.get(field), str) or not record[field].strip()
                for field in required
            ):
                raise ValueError(f"{path}, record {index}: missing or invalid document fields.")
            topics = record.get("topic")
            if not isinstance(topics, list) or any(
                not isinstance(topic, str) or not topic.strip() for topic in topics
            ):
                raise ValueError(f"{path}, record {index}: topic must be a list of non-empty strings.")
            if record["id"] in seen_ids:
                raise ValueError(f"Duplicate document ID: {record['id']}")
            record = strip_nih_header(record)
            text = clean_document_text(record["text"])
            if not text:
                raise ValueError(f"{path}, record {index}: no text remains after HTML cleanup.")
            seen_ids.add(record["id"])
            documents.append({**record, "text": text,
                              "topic": list(dict.fromkeys(t.strip() for t in topics))})
    if not documents:
        raise ValueError("The supplement datasets contain no documents.")
    return documents


def chunk_text(text, chunk_size=config.CHUNK_SIZE, overlap=config.CHUNK_OVERLAP):
    """Sentence-aware chunks with word overlap for long sentences."""
    if not 0 <= overlap < chunk_size:
        raise ValueError("Require 0 <= overlap < chunk_size.")
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    chunks_out, current = [], []
    for sentence in sentences:
        words = sentence.split()
        if not words:
            continue
        if len(current) + len(words) > chunk_size and current:
            chunks_out.append(" ".join(current))
            current = current[-overlap:] if overlap else []
        while len(words) > chunk_size:
            capacity = chunk_size - len(current)
            current.extend(words[:capacity])
            words = words[capacity:]
            chunks_out.append(" ".join(current))
            current = current[-overlap:] if overlap else []
        current.extend(words)
    if current and (not chunks_out or " ".join(current) != chunks_out[-1]):
        chunks_out.append(" ".join(current))
    return chunks_out


def build_chunks(documents):
    chunks = []
    for document in documents:
        for index, text in enumerate(chunk_text(document["text"])):
            chunks.append({
                "id": f"{document['id']}_{index}",
                "document_id": document["id"],
                "text": text,
                "title": document["title"],
                "source": document["source"],
                "url": document["url"],
                "topic": document["topic"],
            })
    return chunks
