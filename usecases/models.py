"""Data containers returned by use cases."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class TranscriptData:
    """Raw transcription of a single media file."""

    filepath: str
    text: str


@dataclass(frozen=True)
class SummaryData:
    """Markdown summary generated for a single media file."""

    filepath: str
    title: str
    markdown: str
    style: str = "outline"
    transcript_text: str | None = field(default=None, repr=False)
