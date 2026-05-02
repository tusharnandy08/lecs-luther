# lecs-luther

Turn a YouTube link (lecture, podcast, educational video) into a detailed Markdown
notes file with screenshots from the video at the moments where the visual matters
(slides, blackboards, demonstrations).

Powered by Gemini 3 for video understanding — passes the YouTube URL directly to
the model, no separate transcription step.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .

cp .env.example .env
# put your Gemini API key in .env
```

External tools required: `ffmpeg`, `yt-dlp` (both must be on `PATH`).

## Usage

```bash
lecs "https://www.youtube.com/watch?v=VIDEO_ID"
```

Options:
- `--out <dir>` — output root (default `./output`). Each video lands in `<dir>/<video_id>/`.
- `--quality flash|pro` — model tier. `flash` is the cheap default (~$0.45 / 90-min lecture); `pro` for dense technical content (~$2.30 / 90-min).
- `--cookies-browser firefox|chrome|safari` — pull YouTube cookies from a local browser if you hit 403s.
- `--no-cache` — re-call Gemini even if a cached response exists.

Output layout:

```
output/<video_id>/
  notes.md
  frames/
    00-12-34.png
    00-15-22.png
    ...
  source.mp4
  source.info.json
  gemini_response.json   # cached for re-runs
```

## What's in / what's not (v1)

- ✅ Markdown notes with embedded screenshots
- ✅ Gemini 3 (Flash default, Pro flag) via direct YouTube URL ingest
- ✅ Parallel Gemini call + yt-dlp download
- ✅ Response caching for cheap re-runs
- ⛔ Video clips (only screenshots for now)
- ⛔ Near-duplicate frame de-dup (planned)
- ⛔ Long-video chunking by chapters (planned)
- ⛔ Speaker diarization for podcasts (planned)
