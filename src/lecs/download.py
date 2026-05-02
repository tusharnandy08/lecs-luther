"""yt-dlp wrapper: download a YouTube video + its info.json."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from pathlib import Path


FORMAT = "bv*[height<=720][vcodec^=avc1]+ba[ext=m4a]/b[height<=720]/b"


@dataclass
class DownloadResult:
    video_path: Path
    info: dict


async def download(url: str, out_dir: Path, cookies_browser: str | None = None) -> DownloadResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    output_template = str(out_dir / "source.%(ext)s")

    args = [
        "yt-dlp",
        "-f", FORMAT,
        "--merge-output-format", "mp4",
        "--write-info-json",
        "--no-progress",
        "-o", output_template,
        url,
    ]
    if cookies_browser:
        args.extend(["--cookies-from-browser", cookies_browser])

    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"yt-dlp failed (exit {proc.returncode}):\n{stderr.decode()}")

    video_path = out_dir / "source.mp4"
    info_path = out_dir / "source.info.json"
    if not video_path.exists():
        raise RuntimeError(f"yt-dlp finished but {video_path} is missing")

    info = json.loads(info_path.read_text()) if info_path.exists() else {}
    return DownloadResult(video_path=video_path, info=info)
