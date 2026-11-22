"""Central configuration. Override via environment variables."""
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")
DATASET_PATHS = (
    PROJECT_ROOT / "data/europe-pmc-api/supplement_documents_v2.json",
    PROJECT_ROOT / "data/nih-api/nih_supplements_retopic.json",
)
CACHE_DIR = Path(os.environ.get("SUPPLIFO_CACHE", PROJECT_ROOT / ".cache"))
CHROMA_DIR = CACHE_DIR / "chroma"
OUTPUT_DIR = PROJECT_ROOT / "eval" / "runs"

LLM_MODEL = os.environ.get("SUPPLIFO_LLM_MODEL", "aws-nova-pro-v1")
CHECK_MODEL = os.environ.get("SUPPLIFO_CHECK_MODEL", "scx-gpt-oss-120b")
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION_NAME = "medical_evidence"

SMOG_TARGET = 8.0
SMOG_CEILING = 9.0  # a verified draft above the target but at or below this is still released
CHUNK_SIZE = 200
CHUNK_OVERLAP = 30
EMBEDDING_BATCH_SIZE = 128


def api_credentials():
    try:
        return os.environ["COMP3110_API_KEY"], os.environ["COMP3110_MODEL_BASE_URL"]
    except KeyError as exc:
        raise RuntimeError(f"Set {exc.args[0]} before running LLM stages.") from None
