"""Click-based CLI entry point for the video transcriber."""

from __future__ import annotations

import asyncio
import logging
import sys
from pathlib import Path

# Allow ``python cli/main.py`` from any working directory.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

import click  # noqa: E402

import logging

from config.settings import Settings, load_settings, _normalize_device  # noqa: E402
from repository.video import VideoRepository  # noqa: E402
logger = logging.getLogger(__name__)
from usecases.processor import (  # noqa: E402
    ProcessingError,
    ProgressEvent,
    VideoProcessor,
    build_dry_run_report,
)
from usecases.scan import ScanError, scan_folder  # noqa: E402
from usecases.summarize import SummarizeUseCase, APIKeyNotFoundError  # noqa: E402
from usecases.transcribe import TranscribeUseCase  # noqa: E402


def _configure_logging(verbose: bool, debug: bool) -> None:
    # Windows consoles/pipes often default to a legacy codepage (cp1252/cp866),
    # which crashes when logging Cyrillic file names or transcript text.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001 - best effort
                pass
    level = logging.WARNING
    if verbose:
        level = logging.INFO
    if debug:
        level = logging.DEBUG
    logging.basicConfig(
        level=level,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )


def _progress_printer(event: ProgressEvent) -> None:
    prefix = f"[{event.index}/{event.total}] {event.step}"
    if event.done and event.error is None:
        click.echo(f"{prefix} {event.filename} - done ({event.percent}%)")
    elif event.done and event.error is not None:
        click.echo(f"{prefix} {event.filename} - FAILED: {event.error}")
    else:
        click.echo(f"{prefix} Processing {event.filename}... ({event.percent}%)")


def _build_processor(
    settings,
    *,
    style: str,
    output_md: str,
    transcribe_only: bool = False,
) -> VideoProcessor:
    repository = VideoRepository.for_output_dir(Path(output_md).expanduser().resolve().parent)
    transcribe_usecase = TranscribeUseCase(
        device=settings.TRANSCRIBE_DEVICE,
        language=settings.TRANSCRIBE_LANGUAGE,
    )
    summarize_usecase = SummarizeUseCase(
        model_name=settings.SUMMARY_MODEL_NAME or "qwen/qwen3.5-9b",
        default_style=style,
    )
    return VideoProcessor(
        transcribe_usecase,
        summarize_usecase,
        repository,
        max_workers=settings.DEFAULT_PARALLEL,
        style=style,
        transcribe_only=transcribe_only,
        progress=_progress_printer,
    )


@click.group()
def transcribe_cli() -> None:
    """Transcribe lecture videos and write markdown summaries using local LLMs."""


@transcribe_cli.command("transcribe")
@click.option(
    "--folder",
    "folder_path",
    type=click.Path(file_okay=False, path_type=str),
    default=None,
    help="Directory with .mp3/.mp4/.wav files (required unless --summarize-only).",
)
@click.option(
    "--output",
    "output_path",
    type=click.Path(dir_okay=False, path_type=str),
    required=True,
    help="Output markdown file path.",
)
@click.option(
    "--parallel",
    type=click.IntRange(1, 20),
    default=3,
    show_default=True,
    help="Maximum number of concurrent jobs.",
)
@click.option(
    "--dry-run",
    is_flag=True,
    default=False,
    help="List files and estimated time without making API calls.",
)
@click.option(
    "--transcribe-only",
    is_flag=True,
    default=False,
    help="Write raw transcripts instead of summaries.",
)
@click.option(
    "--summarize-only",
    is_flag=True,
    default=False,
    help="Skip transcription and summarize --input text instead.",
)
@click.option(
    "--input",
    "input_value",
    default=None,
    help="Text, text file path, or '-' for stdin (used with --summarize-only).",
)
@click.option(
    "--style",
    type=click.Choice(["outline", "sections", "brief", "detailed"]),
    default="outline",
    show_default=True,
    help="Summarization style.",
)
@click.option("--verbose", is_flag=True, default=False, help="Detailed progress logs.")
@click.option("--debug", is_flag=True, default=False, help="API request logging.")
def transcribe_command(
    folder_path: str | None,
    output_path: str,
    parallel: int,
    dry_run: bool,
    transcribe_only: bool,
    summarize_only: bool,
    input_value: str | None,
    style: str,
    verbose: bool,
    debug: bool,
) -> None:
    """Run the transcription/summarization pipeline for a folder."""
    _configure_logging(verbose, debug)

    if transcribe_only and summarize_only:
        raise click.UsageError("--transcribe-only and --summarize-only are mutually exclusive")
    if summarize_only and not input_value:
        raise click.UsageError("--summarize-only requires --input <text|path|->")
    if not summarize_only and not folder_path:
        raise click.UsageError("--folder is required")

    # Load settings from .env file (pydantic-settings)
    try:
        settings = load_settings(parallel=parallel)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc

    # For local models, we need to ensure OPENAI_API_KEY is set for validation
    if not getattr(settings, "OPENAI_API_KEY", "") and not getattr(settings, "VIDEO_API_KEY", ""):
        logger.warning("No API key configured - proceeding with local LLM only")

    # ----------------------------------------------------------- summarize-only
    if summarize_only:
        try:
            processor = _build_processor(
                settings,
                style=style,
                output_md=output_path,
            )
            text = input_value or "-"
            p = Path(text).expanduser()
            if p.is_file():
                content = p.read_text(encoding="utf-8")
            elif text == "-":
                content = sys.stdin.read()
            else:
                content = text

            summary = asyncio.run(processor.summarize_text(content, output_path))
            click.echo(f"Summary written to {Path(output_path).resolve()} ({summary.style})")
        except Exception as exc:
            raise click.ClickException(str(exc)) from exc
        return

    # --------------------------------------------------------------- scan files
    try:
        video_paths = scan_folder(folder_path or "")
    except ScanError as exc:
        raise click.ClickException(str(exc)) from exc

    if not video_paths:
        raise click.ClickException(f"No video files found in {folder_path}")

    # ------------------------------------------------------------------- dry-run
    if dry_run:
        report = asyncio.run(
            build_dry_run_report(
                video_paths,
                parallel=settings.DEFAULT_PARALLEL,
                transcribe_only=transcribe_only,
                style=style,
            )
        )
        click.echo(report)
        return

    # --------------------------------------------------------------- real run
    try:
        processor = _build_processor(
            settings,
            style=style,
            output_md=output_path,
            transcribe_only=transcribe_only,
        )
        summaries = asyncio.run(processor.process_batch(video_paths, output_path))
    except Exception as exc:
        raise click.ClickException(str(exc)) from exc

    failed = len(processor.failures)
    completed = len(summaries)
    click.echo(
        f"Completed {completed}/{len(video_paths)} videos. "
        f"Output written to {Path(output_path).resolve()}"
    )
    if failed:
        click.echo(f"Failed files: {failed}. See {output_path} for details.", err=True)
        raise SystemExit(1)


if __name__ == "__main__":  # pragma: no cover - manual entry point
    transcribe_cli()
