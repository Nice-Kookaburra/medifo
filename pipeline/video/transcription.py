
from functools import lru_cache

import torch
import whisper


@lru_cache(maxsize=1)
def get_whisper_model():
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return whisper.load_model("medium", device=device)


def transcribe_video(video_path: str) -> dict:
    model = get_whisper_model()

    result = model.transcribe(
        video_path,
        fp16=torch.cuda.is_available(),
        task="transcribe",
    )

    return {
        "text": result["text"].strip(),
        "language": result.get("language"),
        "segments": [
            {
                "start": segment["start"],
                "end": segment["end"],
                "text": segment["text"].strip(),
            }
            for segment in result["segments"]
        ],
    }
