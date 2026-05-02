"""Assemble the final Markdown by substituting [snapshot at MM:SS — caption] markers
with image references, and prepending a metadata header."""

from __future__ import annotations

import re
from pathlib import Path

from .frames import format_seconds, parse_timestamp
from .gemini import NotesResponse


SNAPSHOT_MARKER = re.compile(
    r"\[snapshot at (?P<ts>\d{1,2}(?::\d{2}){1,2})(?:\s*[—-]\s*(?P<caption>[^\]]+))?\]",
    re.IGNORECASE,
)


def _frame_filename(ts: str) -> str:
    return f"{format_seconds(parse_timestamp(ts))}.png"


def assemble(
    notes: NotesResponse,
    info: dict,
    youtube_url: str,
    available_frames: set[str],
) -> str:
    """Substitute markers with image references; drop markers whose frame failed.

    `available_frames` is the set of frame filenames that actually exist on disk
    (after extraction + de-dup). Markers pointing at missing frames are stripped.
    """
    def replace(match: re.Match) -> str:
        ts = match.group("ts")
        caption = (match.group("caption") or "").strip() or f"Snapshot at {ts}"
        filename = _frame_filename(ts)
        if filename not in available_frames:
            return ""
        alt = caption.replace("]", "").replace("[", "").replace('"', "&quot;")
        return f'<img src="./frames/{filename}" alt="{alt} — {ts}" width="50%">'

    body = SNAPSHOT_MARKER.sub(replace, notes.notes_markdown)

    title = info.get("title") or "Untitled"
    channel = info.get("uploader") or info.get("channel") or "Unknown"
    duration = info.get("duration")
    duration_str = _format_duration(duration) if duration else "Unknown"

    header = (
        f"# {title}\n\n"
        f"- **Source:** [{youtube_url}]({youtube_url})\n"
        f"- **Channel:** {channel}\n"
        f"- **Duration:** {duration_str}\n\n"
        f"---\n\n"
    )
    return header + body.strip() + "\n"


def _format_duration(seconds: int) -> str:
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}h {m}m {s}s"
    return f"{m}m {s}s"
