"""VideoProcessor: orchestrates scanning, transcription, summarization and output."""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import subprocess
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import aiofiles

from config.settings import DEFAULT_PARALLEL, ESTIMATED_MB_PER_SECOND
from repository.video import VideoRepository
from usecases.models import SummaryData
from usecases.scan import scan_folder
from usecases.summarize import DEFAULT_STYLE, SummarizeUseCase, TranscribeError
from usecases.transcribe import TranscribeUseCase, TranscribeError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ProgressEvent:
    """Progress notification emitted while a batch is processed."""

    index: int
    total: int
    step: str
    filename: str
    done: bool = False
    error: str | None = None

    @property
    def percent(self) -> int:
        if self.total <= 0:
            return 0
        finished = self.index - 1 + (1 if self.done else 0)
        return int(finished / self.total * 100)


ProgressCallback = Callable[[ProgressEvent], None]


class ProcessingError(Exception):
    """Raised when a batch cannot be processed at all."""


def _slugify(value: str) -> str:
    slug = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE).strip().lower()
    slug = re.sub(r"[\s_]+", "-", slug)
    return slug or "summary"


def _anchor(value: str) -> str:
    anchor = value.strip().lower()
    anchor = re.sub(r"[^\w\s-]", "", anchor, flags=re.UNICODE)
    return re.sub(r"\s+", "-", anchor)


def _strip_leading_h1(markdown: str) -> str:
    """Drop a leading '# Title' line; the combined document supplies its own."""
    lines = markdown.splitlines()
    index = 0
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index < len(lines) and lines[index].strip().startswith("# "):
        lines = lines[index + 1 :]
    return "\n".join(lines).strip()


def format_duration(seconds: float | None) -> str:
    """Human readable duration, e.g. '45 min' or '2 h 05 min'."""
    if seconds is None:
        return "unknown"
    total_minutes = max(1, round(seconds / 60))
    hours, minutes = divmod(total_minutes, 60)
    if hours:
        return f"{hours} h {minutes:02d} min"
    return f"{minutes} min"


class VideoProcessor:
    """Shared orchestrator, independent from the CLI transport."""

    def __init__(
        self,
        transcribe_usecase: TranscribeUseCase,
        summarize_usecase: SummarizeUseCase,
        repository: VideoRepository | None = None,
        *,
        max_workers: int = DEFAULT_PARALLEL,
        style: str = DEFAULT_STYLE,
        transcribe_only: bool = False,
        progress: ProgressCallback | None = None,
    ) -> None:
        if max_workers < 1:
            raise ValueError("max_workers must be at least 1")
        self.transcribe_usecase = transcribe_usecase
        self.summarize_usecase = summarize_usecase
        self.repository = repository
        self.max_workers = max_workers
        self.style = style
        self.transcribe_only = transcribe_only
        self._progress = progress
        self.failures: dict[str, str] = {}

    # ----------------------------------------------------------------- progress
    def _emit(
        self,
        index: int,
        total: int,
        step: str,
        filename: str,
        *,
        done: bool = False,
        error: str | None = None,
    ) -> None:
        if self._progress is None:
            return
        try:
            self._progress(
                ProgressEvent(
                    index=index,
                    total=total,
                    step=step,
                    filename=filename,
                    done=done,
                    error=error,
                )
            )
        except Exception:  # noqa: BLE001 - progress must never break processing
            logger.debug("Progress callback failed", exc_info=True)

    # ------------------------------------------------------------------ single
    async def process_video(self, video_path: str) -> SummaryData:
        """Transcribe (and optionally summarize) one media file."""
        transcript = await self.transcribe_usecase.transcribe(video_path)
        
        # Extract filepath and text from dict or use direct values
        if isinstance(transcript, dict):
            transcript_text = transcript.get("text", "")
            transcript_filepath = transcript.get("filepath", video_path)
        else:
            transcript_text = transcript.text if hasattr(transcript, "text") else str(transcript)
            transcript_filepath = transcript.filepath if hasattr(transcript, "filepath") else video_path

        if self.transcribe_only:
            title = Path(video_path).stem
            return SummaryData(
                filepath=transcript_filepath or video_path,
                title=title,
                markdown=transcript_text,
                style="transcript",
                transcript_text=transcript_text,
            )

        summary = await self.summarize_usecase.summarize(
            transcript_text,
            style=self.style,
            title=Path(video_path).stem,
        )
        return SummaryData(
            filepath=transcript_filepath or video_path,
            title=summary.title,
            markdown=summary.markdown,
            style=summary.style,
            transcript_text=transcript_text,
        )

    # ------------------------------------------------------------------- batch
    async def process_batch(
        self,
        video_paths: Sequence[str],
        output_md: str,
    ) -> dict[str, SummaryData]:
        """Process files concurrently (bounded by max_workers) and write output."""
        if not video_paths:
            raise ProcessingError("No video files found")

        output_path = Path(output_md).expanduser().resolve()
        output_dir = output_path.parent
        output_dir.mkdir(parents=True, exist_ok=True)

        semaphore = asyncio.Semaphore(self.max_workers)
        total = len(video_paths)

        async def _worker(index: int, path: str) -> SummaryData | None:
            filename = Path(path).name
            step = "Transcribe" if self.transcribe_only else "Transcribe/Summarize"
            self._emit(index, total, step, filename)
            async with semaphore:
                try:
                    summary = await self.process_video(path)
                except Exception as exc:  # noqa: BLE001 - one bad file must not stop the batch
                    error_type = getattr(exc, "error_type", "PROCESSING_ERROR")
                    retry_count = int(getattr(exc, "retry_count", 0))
                    logger.error("Failed to process %s: %s", path, exc)
                    self.failures[path] = f"{error_type}: {exc}"
                    if self.repository is not None:
                        await asyncio.to_thread(
                            self.repository.save_error,
                            path,
                            error_type,
                            str(exc),
                            retry_count=retry_count,
                        )
                    self._emit(
                        index, total, step, filename, done=True, error=str(exc)
                    )
                    return None

            artifact = await self._write_single(summary, output_dir)
            if self.repository is not None:
                await asyncio.to_thread(
                    self.repository.save_processed,
                    path,
                    None if self.transcribe_only else str(artifact),
                    transcript_path=str(artifact) if self.transcribe_only else None,
                )
            self._emit(index, total, step, filename, done=True)
            return summary

        results = await asyncio.gather(
            *(_worker(i, path) for i, path in enumerate(video_paths, start=1))
        )
        summaries = {s.filepath: s for s in results if s is not None}

        await self._write_combined(summaries, output_path)
        return summaries

    async def _write_single(self, summary: SummaryData, output_dir: Path) -> Path:
        """Write the per-video artifact (markdown summary or plain transcript)."""
        source = Path(summary.filepath)
        # Media files in different subfolders often share the same file name, so
        # include the parent folder to keep per-file artifacts unique.
        parent = source.parent.name
        stem = _slugify(f"{parent}-{source.stem}" if parent else source.stem)
        if self.transcribe_only:
            target = output_dir / f"{stem}.transcript.txt"
            content = summary.markdown.strip() + "\n"
        else:
            target = output_dir / f"{stem}.md"
            content = summary.markdown.strip() + "\n"
        async with aiofiles.open(target, "w", encoding="utf-8") as handle:
            await handle.write(content)
        return target

    async def _write_combined(
        self,
        summaries: dict[str, SummaryData],
        output_path: Path,
    ) -> None:
        """Write one Markdown document with TOC for all summaries."""
        generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
        heading = "Lecture transcripts" if self.transcribe_only else "Lecture summaries"
        lines: list[str] = [
            f"# {heading}",
            "",
            f"_Generated {generated} · {len(summaries)} file(s)_",
            "",
        ]

        if not self.transcribe_only:
            lines += ["## Table of Contents", ""]
            used_anchors: dict[str, int] = {}
            for position, summary in enumerate(summaries.values(), start=1):
                title = summary.title or f"File {position}"
                base = _anchor(title)
                count = used_anchors.get(base, 0)
                used_anchors[base] = count + 1
                anchor = base if count == 0 else f"{base}-{count}"
                lines.append(f"{position}. [{title}](#{anchor})")
            lines.append("")

        for position, summary in enumerate(summaries.values(), start=1):
            title = summary.title or Path(summary.filepath).stem
            lines += ["---", "", f"## {position}. {title}", ""]
            lines.append(f"> Source: `{summary.filepath}`")
            if not self.transcribe_only and summary.style != "outline":
                lines.append(f"> Style: `{summary.style}`")
            lines.append("")
            body = summary.markdown.strip()
            if not self.transcribe_only and body.startswith("# "):
                body = _strip_leading_h1(body)
            lines.append(body)
            lines.append("")

        if self.failures:
            lines += ["---", "", "## Failed files", ""]
            for path, message in self.failures.items():
                lines.append(f"- `{path}` — {message}")
            lines.append("")

        async with aiofiles.open(output_path, "w", encoding="utf-8") as handle:
            await handle.write("\n".join(lines).rstrip() + "\n")

    # -------------------------------------------------------------- summarize
    async def summarize_text(self, text: str, output_md: str, *, title: str = "Lecture") -> SummaryData:
        """Summarize standalone text (``--summarize-only``) into a document."""
        summary = await self.summarize_usecase.summarize(
            text, style=self.style, title=title
        )
        output_path = Path(output_md).expanduser().resolve()
        output_path.parent.mkdir(parents=True, exist_ok=True)
        await self._write_combined({summary.filepath or title: summary}, output_path)
        return summary

    # ----------------------------------------------------------------- dry-run
    async def dry_run_folder(self, folder_path: str, *, parallel: int) -> str:
        """Build a dry-run report for a folder without any API calls."""
        paths = await asyncio.to_thread(scan_folder, folder_path)
        report = await self.dry_run(paths, parallel=parallel)
        return report

    async def dry_run(self, video_paths: Sequence[str], *, parallel: int) -> str:
        """List files with metadata and estimate total processing time."""
        return await build_dry_run_report(
            video_paths,
            parallel=parallel,
            transcribe_only=self.transcribe_only,
            style=self.style,
        )


async def build_dry_run_report(
    video_paths: Sequence[str],
    *,
    parallel: int,
    transcribe_only: bool = False,
    style: str = DEFAULT_STYLE,
) -> str:
    """Render a dry-run report without touching the API or the database."""
    if not video_paths:
        return "No video files found"

    sizes = await asyncio.gather(
        *(asyncio.to_thread(_file_size, path) for path in video_paths)
    )
    durations = await asyncio.gather(
        *(asyncio.to_thread(_probe_duration, path) for path in video_paths)
    )

    estimate_seconds = 0.0
    lines = [f"Found {len(video_paths)} video files:"]
    for path, size, duration in zip(video_paths, sizes, durations, strict=True):
        size_mb = size / (1024 * 1024)
        estimate_seconds += size_mb / ESTIMATED_MB_PER_SECOND
        lines.append(
            f"  - {Path(path).name}  ({size_mb:.1f} MB, {format_duration(duration)})"
        )

    parallel = max(1, parallel)
    wall_seconds = estimate_seconds / parallel
    steps = "transcribe-only" if transcribe_only else f"transcribe+summarize ({style})"
    lines += [
        "",
        f"Pipeline: {steps}",
        f"Estimated time: ~{format_duration(wall_seconds)} (at {parallel} parallel jobs)",
        "Dry run: no API calls will be made.",
    ]
    return "\n".join(lines)


def _file_size(path: str) -> int:
    try:
        return Path(path).stat().st_size
    except OSError:
        return 0


def _probe_duration(path: str) -> float | None:
    """Read media duration via ffprobe when it is installed."""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        return None
    try:
        completed = subprocess.run(  # noqa: S603 - fixed executable and argument list
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                path,
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return float(completed.stdout.strip())
    except (OSError, ValueError):
        return None
