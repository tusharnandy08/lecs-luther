"""Orchestrate: parallel(Gemini, yt-dlp) → ffmpeg loop → markdown assembly."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import gemini
from .assembly import assemble
from .download import download
from .frames import extract_frame, format_seconds, parse_timestamp


VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


@dataclass
class RunResult:
    out_dir: Path
    notes_path: Path
    frames_extracted: int
    frames_failed: int


def extract_video_id(url: str) -> str:
    """Pull the YouTube video ID from a watch URL, youtu.be short link, or shorts URL."""
    parsed = urlparse(url)
    host = parsed.hostname or ""
    if "youtu.be" in host:
        candidate = parsed.path.lstrip("/")
    elif "youtube.com" in host:
        if parsed.path.startswith("/shorts/"):
            candidate = parsed.path.split("/")[2]
        else:
            candidate = parse_qs(parsed.query).get("v", [""])[0]
    else:
        candidate = ""
    if not VIDEO_ID_RE.match(candidate):
        raise ValueError(f"Could not extract a YouTube video ID from {url!r}")
    return candidate


async def run(
    youtube_url: str,
    out_root: Path,
    model: str = gemini.MODEL_FLASH,
    cookies_browser: str | None = None,
    use_cache: bool = True,
) -> RunResult:
    video_id = extract_video_id(youtube_url)
    out_dir = out_root / video_id
    out_dir.mkdir(parents=True, exist_ok=True)
    frames_dir = out_dir / "frames"
    cache_path = out_dir / "gemini_response.json"

    cached = gemini.load_cached(cache_path) if use_cache else None

    if cached is not None:
        print(f"[cache] reusing {cache_path}")
        gemini_task = asyncio.create_task(_return(cached))
    else:
        print(f"[gemini] analyzing {youtube_url} with {model}")
        gemini_task = asyncio.create_task(gemini.analyze(youtube_url, model=model))

    print(f"[yt-dlp] downloading {youtube_url} → {out_dir}")
    download_task = asyncio.create_task(
        download(youtube_url, out_dir, cookies_browser=cookies_browser)
    )

    gemini_result, dl_result = await asyncio.gather(gemini_task, download_task)

    if cached is None:
        gemini.save_cache(gemini_result, cache_path)
        print(f"[gemini] cached → {cache_path}")

    snapshots = gemini_result.response.snapshots
    print(f"[gemini] {len(snapshots)} snapshots requested")

    extracted: set[str] = set()
    failed = 0
    for snap in snapshots:
        try:
            seconds = parse_timestamp(snap.timestamp_mmss)
        except ValueError as e:
            print(f"[skip] bad timestamp {snap.timestamp_mmss!r}: {e}")
            failed += 1
            continue
        filename = f"{format_seconds(seconds)}.png"
        out_path = frames_dir / filename
        try:
            await extract_frame(dl_result.video_path, seconds, out_path)
            extracted.add(filename)
        except Exception as e:
            print(f"[skip] frame {snap.timestamp_mmss}: {e}")
            failed += 1

    print(f"[frames] extracted {len(extracted)}, failed {failed}")

    markdown = assemble(
        notes=gemini_result.response,
        info=dl_result.info,
        youtube_url=youtube_url,
        available_frames=extracted,
    )
    notes_path = out_dir / "notes.md"
    notes_path.write_text(markdown)

    return RunResult(
        out_dir=out_dir,
        notes_path=notes_path,
        frames_extracted=len(extracted),
        frames_failed=failed,
    )


async def _return(value):
    return value
