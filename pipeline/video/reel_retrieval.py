
import ipaddress
import re
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

import yt_dlp


class ReelRetrievalError(Exception):
    """Raised when an Instagram Reel cannot be retrieved."""


REEL_PATTERN = re.compile(
    r"^/reel/([A-Za-z0-9_-]+)/?$"
)

MAX_FILE_SIZE = 100 * 1024 * 1024  # 100 MB
MAX_DURATION = 180  # 3 minutes


def validate_reel_url(url: str) -> str:
    """Validate and normalise an Instagram Reel URL."""

    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        raise ReelRetrievalError("Invalid Reel URL.")

    if parsed.scheme != "https":
        raise ReelRetrievalError(
            "Only HTTPS Instagram links are supported."
        )

    if parsed.username or parsed.password or parsed.port:
        raise ReelRetrievalError("Invalid Instagram URL.")

    hostname = (parsed.hostname or "").lower()

    if hostname not in {
        "instagram.com",
        "www.instagram.com",
    }:
        raise ReelRetrievalError(
            "Only Instagram Reel links are supported."
        )

    if not REEL_PATTERN.fullmatch(parsed.path):
        raise ReelRetrievalError(
            "The URL must point to an Instagram Reel."
        )

    reel_id = REEL_PATTERN.fullmatch(parsed.path).group(1)

    return f"https://www.instagram.com/reel/{reel_id}/"


def download_reel(url: str, output_dir: Path) -> Path:
    """
    Download a publicly accessible Instagram Reel.

    Returns the downloaded video path.
    """

    url = validate_reel_url(url)

    output_dir.mkdir(parents=True, exist_ok=True)

    options = {
        "outtmpl": str(output_dir / "reel.%(ext)s"),
        "format": "best[ext=mp4]/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": False,
        "retries": 2,
        "fragment_retries": 2,
        "socket_timeout": 20,
        "max_filesize": MAX_FILE_SIZE,
        "restrictfilenames": True,
    }

    try:
        with yt_dlp.YoutubeDL(options) as downloader:
            info = downloader.extract_info(
                url,
                download=False,
            )

            if not info:
                raise ReelRetrievalError(
                    "No video information was found."
                )

            duration = info.get("duration")

            if duration is not None and duration > MAX_DURATION:
                raise ReelRetrievalError(
                    "Reel exceeds the 3-minute limit."
                )

            filesize = (
                info.get("filesize")
                or info.get("filesize_approx")
            )

            if filesize is not None and filesize > MAX_FILE_SIZE:
                raise ReelRetrievalError(
                    "Reel exceeds the 100 MB limit."
                )

            downloader.process_ie_result(
                info,
                download=True,
            )

    except ReelRetrievalError:
        raise
    except yt_dlp.utils.DownloadError as exc:
        raise ReelRetrievalError(
            "Unable to retrieve this Reel. "
            "It may be private, unavailable, "
            "or restricted by Instagram."
        ) from exc

    files = [
        path
        for path in output_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in {
            ".mp4", ".webm", ".mkv", ".mov"
        }
    ]

    if not files:
        raise ReelRetrievalError(
            "No supported video file was downloaded."
        )

    video_path = max(
        files,
        key=lambda path: path.stat().st_size,
    )

    if video_path.stat().st_size > MAX_FILE_SIZE:
        raise ReelRetrievalError(
            "Downloaded Reel exceeds 100 MB."
        )

    return video_path
