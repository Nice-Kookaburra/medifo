import asyncio
import os
import tempfile
from fastapi import FastAPI, File, HTTPException, UploadFile
from pipeline.video.transcription import transcribe_video
from pipeline.routes import router
from pathlib import Path
from tempfile import TemporaryDirectory
from pydantic import BaseModel
from pipeline.video.reel_retrieval import (
    download_reel,
    ReelRetrievalError,
)
from pipeline.video.transcription import transcribe_video
from pipeline.api import answer_user


app = FastAPI()

app.include_router(router)

class ReelRequest(BaseModel):
    url: str

class ReelAnalyzeRequest(BaseModel):
    url: str

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reel/transcribe-file")
async def transcribe_reel_file(
    file: UploadFile = File(...)
):
    if file.content_type not in {
        "video/mp4",
        "video/quicktime",
        "audio/mpeg",
        "audio/wav",
        "audio/mp4",
    }:
        raise HTTPException(
            status_code=415,
            detail="Unsupported media type.",
        )

    max_bytes = 50 * 1024 * 1024
    suffix = ".mp4"

    if file.content_type == "audio/mpeg":
        suffix = ".mp3"
    elif file.content_type == "audio/wav":
        suffix = ".wav"
    elif file.content_type == "video/quicktime":
        suffix = ".mov"
    elif file.content_type == "audio/mp4":
        suffix = ".m4a"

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
        raise HTTPException(
            status_code=500,
            detail="Unable to transcribe the media file.",
        )
    finally:
        await file.close()
        if path and os.path.exists(path):
            os.remove(path)

@app.post("/reel/transcribe")
async def transcribe_reel(request: ReelRequest):
    def process_reel():
        with TemporaryDirectory(prefix="medifo_reel_") as temp:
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
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Unable to process this Reel.",
        )

@app.post("/reel/analyze")
async def analyze_reel(request: ReelAnalyzeRequest):
    def process_reel():
        with TemporaryDirectory(
            prefix="medifo_reel_"
        ) as temp_dir:

            # 1. Download the Instagram Reel
            video_path = download_reel(
                request.url,
                Path(temp_dir),
            )

            # 2. Transcribe its audio
            transcription = transcribe_video(
                str(video_path)
            )

            transcript = transcription["text"].strip()

            if not transcript:
                raise ValueError(
                    "No speech was detected in this Reel."
                )

            # 3. Reuse the existing Medifo pipeline
            # This includes multi-claim extraction.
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
        # Log the actual exception on the server.
        import logging
        logging.exception("Reel analysis failed")

        raise HTTPException(
            status_code=500,
            detail="Unable to analyse this Reel.",
        )
