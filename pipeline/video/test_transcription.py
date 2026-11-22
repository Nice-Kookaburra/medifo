
from pathlib import Path

from pipeline.video.transcription import transcribe_video


def main():
    video_path = Path("test_reel.mp4") # Make a video

    if not video_path.exists():
        raise FileNotFoundError(
            "Place test_reel.mp4 in the Supplifo root directory."
        )

    result = transcribe_video(str(video_path))

    print("\nLanguage:", result["language"])
    print("\nTranscript:")
    print(result["text"])

    print("\nSegments:")
    for segment in result["segments"]:
        print(
            f"[{segment['start']:.1f}s - "
            f"{segment['end']:.1f}s] "
            f"{segment['text']}"
        )


if __name__ == "__main__":
    main()
