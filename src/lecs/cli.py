"""Typer CLI entry point: `lecs <youtube-url>`."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

import typer
from dotenv import load_dotenv

from . import gemini, pipeline


app = typer.Typer(add_completion=False, no_args_is_help=True)


@app.command()
def main(
    url: Annotated[str, typer.Argument(help="YouTube URL")],
    out: Annotated[Path, typer.Option("--out", help="Output directory root")] = Path("./output"),
    quality: Annotated[str, typer.Option("--quality", help="flash | pro")] = "flash",
    cookies_browser: Annotated[
        str | None,
        typer.Option("--cookies-browser", help="Browser to pull cookies from (firefox|chrome|safari)"),
    ] = None,
    no_cache: Annotated[bool, typer.Option("--no-cache", help="Re-call Gemini even if cached")] = False,
) -> None:
    """Process a YouTube video into Markdown notes + screenshots."""
    load_dotenv()
    model = {"flash": gemini.MODEL_FLASH, "pro": gemini.MODEL_PRO}.get(quality)
    if model is None:
        raise typer.BadParameter(f"--quality must be 'flash' or 'pro', got {quality!r}")

    result = asyncio.run(
        pipeline.run(
            youtube_url=url,
            out_root=out,
            model=model,
            cookies_browser=cookies_browser,
            use_cache=not no_cache,
        )
    )

    typer.echo("")
    typer.echo(f"Done. Notes: {result.notes_path}")
    typer.echo(f"Frames: {result.frames_extracted} extracted, {result.frames_failed} failed")


if __name__ == "__main__":
    app()
