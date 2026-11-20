
import asyncio
import logging
import os
import tempfile

from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel

from pipeline.api import answer_user
from pipeline.video.transcription import transcribe_video
from pipeline.video.reel_retrieval import (
    download_reel,
    ReelRetrievalError,
)


router = APIRouter()
logger = logging.getLogger(__name__)


class ClaimRequest(BaseModel):
    claim: str


class ReelRequest(BaseModel):
    url: str


class ReelAnalyzeRequest(BaseModel):
    url: str


# -----------------------------------------
# 1. Check a supplement claim
# -----------------------------------------

@router.post("/check")
def check(request: ClaimRequest):
    return answer_user(request.claim)


# -----------------------------------------
# 2. Transcribe an uploaded media file
# -----------------------------------------

@router.post("/reel/transcribe-file")
async def transcribe_reel_file(
    file: UploadFile = File(...)
):
    supported_types = {
        "video/mp4",
        "video/quicktime",
        "audio/mpeg",
        "audio/wav",
        "audio/mp4",
    }

    if file.content_type not in supported_types:
        raise HTTPException(
            status_code=415,
            detail="Unsupported media type.",
        )

    suffixes = {
        "video/mp4": ".mp4",
        "video/quicktime": ".mov",
        "audio/mpeg": ".mp3",
        "audio/wav": ".wav",
        "audio/mp4": ".m4a",
    }

    suffix = suffixes[file.content_type]
    max_bytes = 50 * 1024 * 1024
    path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=suffix,
            delete=False,
        ) as temp:
            path = temp.name
            total = 0

            while chunk := await file.read(1024 * 1024):
                total += len(chunk)

                if total > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail="File exceeds 50 MB.",
                    )

                temp.write(chunk)

        result = await asyncio.to_thread(
            transcribe_video,
            path,
        )

        return {
            "ok": True,
            "transcript": result["text"],
            "language": result["language"],
            "segments": result["segments"],
        }

    except HTTPException:
        raise

    except Exception:
        logger.exception("Media transcription failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to transcribe the media file.",
        )

    finally:
        await file.close()

        if path and os.path.exists(path):
            os.remove(path)


# -----------------------------------------
# 3. Transcribe an Instagram Reel URL
# -----------------------------------------

@router.post("/reel/transcribe")
async def transcribe_reel(request: ReelRequest):

    def process_reel():
        with TemporaryDirectory(
            prefix="supplifo_reel_"
        ) as temp:

            video_path = download_reel(
                request.url,
                Path(temp),
            )

            return transcribe_video(str(video_path))

    try:
        result = await asyncio.to_thread(process_reel)

        return {
            "ok": True,
            "url": request.url,
            "transcript": result["text"],
            "language": result["language"],
            "segments": result["segments"],
        }

    except ReelRetrievalError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception:
        logger.exception("Reel transcription failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to process this Reel.",
        )


# -----------------------------------------
# 4. Transcribe and analyse an Instagram Reel
# -----------------------------------------

@router.post("/reel/analyze")
async def analyze_reel(request: ReelAnalyzeRequest):

    def process_reel():
        with TemporaryDirectory(
            prefix="supplifo_reel_"
        ) as temp_dir:

            # Download the Reel
            video_path = download_reel(
                request.url,
                Path(temp_dir),
            )

            # Transcribe its audio
            transcription = transcribe_video(
                str(video_path)
            )

            transcript = transcription["text"].strip()

            if not transcript:
                raise ValueError(
                    "No speech was detected in this Reel."
                )

            # Run the existing RAG pipeline
            analysis = answer_user(transcript)

            return {
                "ok": True,
                "url": request.url,
                "transcription": transcription,
                "analysis": analysis,
            }

    try:
        return await asyncio.to_thread(process_reel)

    except ReelRetrievalError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except Exception:
        logger.exception("Reel analysis failed")
        raise HTTPException(
            status_code=500,
            detail="Unable to analyse this Reel.",
        ) from exc
