"""ffmpeg wrapper: extract a single frame at a precise MM:SS or HH:MM:SS timestamp."""

from __future__ import annotations

import asyncio
from pathlib import Path


def parse_timestamp(ts: str) -> int:
    """Parse 'MM:SS' or 'HH:MM:SS' to total seconds."""
    parts = [int(p) for p in ts.strip().split(":")]
    if len(parts) == 2:
        m, s = parts
        return m * 60 + s
    if len(parts) == 3:
        h, m, s = parts
        return h * 3600 + m * 60 + s
    raise ValueError(f"Unrecognized timestamp format: {ts!r}")


def format_seconds(total: int) -> str:
    """Format seconds as 'HH-MM-SS' (zero-padded, dash-separated for filenames)."""
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}-{m:02d}-{s:02d}"


async def extract_frame(video_path: Path, timestamp_seconds: int, out_path: Path) -> None:
    """Fast coarse seek + accurate fine seek for a frame-accurate extraction.

    See ottverse.com guide: -ss before -i is fast (keyframe seek); -ss after -i
    is decode-accurate. Combine both for accuracy without paying the full decode cost.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)

    coarse_offset = max(0, timestamp_seconds - 2)
    fine_offset = timestamp_seconds - coarse_offset

    args = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel", "error",
        "-ss", str(coarse_offset),
        "-i", str(video_path),
        "-ss", str(fine_offset),
        "-frames:v", "1",
        "-q:v", "2",
        "-update", "1",
        "-y",
        str(out_path),
    ]
    proc = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {timestamp_seconds}s:\n{stderr.decode()}")
    if not out_path.exists():
        raise RuntimeError(f"ffmpeg succeeded but {out_path} is missing")
