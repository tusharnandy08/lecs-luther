"""Gemini call: pass YouTube URL directly, get back notes + snapshot timestamps."""

from __future__ import annotations

import asyncio
import os
import time
from dataclasses import dataclass
from pathlib import Path

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel


MODEL_FLASH = "gemini-3-flash-preview"
MODEL_PRO = "gemini-3-pro-preview"


class Snapshot(BaseModel):
    timestamp_mmss: str
    caption: str
    reason: str


class NotesResponse(BaseModel):
    notes_markdown: str
    snapshots: list[Snapshot]


PROMPT = """You are turning an educational video into a self-contained study handout.

The video is a university lecture, podcast, or educational explainer (TED, 3Blue1Brown, Veritasium, MIT OpenCourseWare, etc.). Your output must let a reader with the relevant background LEARN the topic from the notes alone, without watching the video.

Return JSON with two fields:

1. `notes_markdown` — a textbook-style Markdown handout on the topic.

   Write it AS the teaching material, not as a recap of a video. The reader should feel they are reading a chapter or lecture handout, not a transcript log.

   FORBIDDEN phrasings — do NOT write:
   - "At 02:42, the video introduces..."
   - "Around 05:00, the speaker explains..."
   - "The video then shows..."
   - "At MM:SS, we see..."
   Any prose anchored on a timestamp or on what "the video" / "the speaker" does is wrong. Drop the timestamp from the prose entirely.

   Instead, write directly in the topic's own voice:
   - State definitions as definitions ("An **embedding** is a high-dimensional vector...").
   - Present formulas with their motivation, derivation, and the constraint they solve.
   - Build arguments step by step. If the video walks through a derivation, write the derivation. If it gives an example, work the example.
   - Use proper LaTeX inline (`$...$`) and display (`$$...$$`) math.
   - Use `##` and `###` headings keyed to topics, not to chronology. Sections should be named by concept ("Queries and Keys", "Causal Masking", "Multi-Headed Attention"), not by time range.
   - Be detailed. A 25-minute dense technical video should produce several pages of notes — capture the full chain of reasoning, not a high-level summary.

   Inline, at moments where a visual is essential (a slide diagram, a board with a worked derivation, a demonstration, an animation frame), insert a marker on its own line in EXACTLY this form:

   [snapshot at MM:SS — short caption]

   Use real MM:SS (or HH:MM:SS) from the video. The marker is the ONLY place a timestamp appears in the prose. Place it at the natural point in the narrative where the reader would benefit from seeing the visual — the prose around it should still read as standalone teaching material, not as a reference to "what the video shows at that moment".

2. `snapshots` — a parallel list of every marker you placed, with `timestamp_mmss` (MM:SS or HH:MM:SS), a one-sentence `caption`, and a one-sentence `reason` explaining WHY this visual is worth capturing (e.g. "board contains the full derivation before erasure", "slide introduces the key diagram", "animation frame shows the softmax distribution most clearly").

Snapshot guidance:
- Capture slides at the moment they are most complete / most readable.
- Capture boards/whiteboards just BEFORE the speaker erases or moves on.
- Capture demonstrations and animations at their most informative single frame.
- Do NOT snapshot talking-head shots, generic intros, or moments where the visual adds nothing beyond what the text conveys.
- Do NOT re-render equations or diagrams in LaTeX or text expecting the snapshot to substitute — write the math out IN the notes (so the notes stand alone), AND snapshot the visual when the on-screen rendering adds something the text can't (a labelled diagram, a multi-step animation frame, spatial layout).
- Quality over quantity. A 60-minute lecture probably warrants 10–30 snapshots, not 100."""


@dataclass
class GeminiResult:
    response: NotesResponse
    raw_text: str


def _call_sync(youtube_url: str, model: str) -> GeminiResult:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    contents = types.Content(
        parts=[
            types.Part(file_data=types.FileData(file_uri=youtube_url, mime_type="video/*")),
            types.Part(text=PROMPT),
        ]
    )
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=NotesResponse,
    )
    delays = [10, 30, 60, 120, 240]
    for attempt, delay in enumerate([0, *delays]):
        if delay:
            print(f"[gemini] {model} 503 — retrying in {delay}s (attempt {attempt}/{len(delays)})")
            time.sleep(delay)
        try:
            resp = client.models.generate_content(model=model, contents=contents, config=config)
            break
        except genai_errors.ServerError as e:
            if e.code != 503 or attempt == len(delays):
                raise
    raw = resp.text or ""
    parsed = NotesResponse.model_validate_json(raw)
    return GeminiResult(response=parsed, raw_text=raw)


async def analyze(youtube_url: str, model: str = MODEL_FLASH) -> GeminiResult:
    return await asyncio.to_thread(_call_sync, youtube_url, model)


def load_cached(path: Path) -> GeminiResult | None:
    if not path.exists():
        return None
    raw = path.read_text()
    return GeminiResult(response=NotesResponse.model_validate_json(raw), raw_text=raw)


def save_cache(result: GeminiResult, path: Path) -> None:
    path.write_text(result.raw_text)
