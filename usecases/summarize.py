"""Summarization use case: local LLM via LMStudio API."""

from __future__ import annotations

import logging
import os
from urllib.parse import urljoin

import httpx
from pydantic_settings import BaseSettings, SettingsConfigDict

from config.settings import DEFAULT_MAX_RETRIES, DEFAULT_STYLE
from usecases.models import SummaryData
from usecases.retry import retry_async

logger = logging.getLogger(__name__)


class APIKeyNotFoundError(Exception):
    """Raised when API key is required but not provided."""


class TranscribeError(Exception):
    """Raised when a transcript cannot be transcribed or summarized."""

    def __init__(
        self,
        message: str,
        *,
        error_type: str = "UNKNOWN_ERROR",
        retry_count: int = 0,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.retry_count = retry_count


STYLE_PROMPTS = {
    "outline": (
        "Summarize the lecture as Markdown: start with a single '# <title>' line, "
        "then a '## Table of Contents' bullet list of the main topics, then "
        '"## Key Points" as nested bullet points grouped by topic, and finish '
        'with "## Takeaways" listing 3-5 actionable items.'
    ),
    "sections": (
        "Summarize the lecture as Markdown with a single '# <title>' line and the "
        'sections "## Introduction", "## Key Points", "## Conclusion". Under '
        '"## Key Points" use one "### <topic>" subsection per main idea with '
        "detailed bullet points."
    ),
    "brief": (
        "Summarize the lecture in 1-2 short paragraphs (plain prose, no headings, "
        "no bullet points, no table of contents). Start with the lecture topic."
    ),
    "detailed": (
        "Produce a detailed Markdown study document: '# <title>', a '## Overview', "
        'then "## Detailed Notes" organized by topic with the full reasoning, '
        'then "## Key Quotes" with short verbatim quotes, and "## Examples" with '
        "all examples mentioned (or 'None mentioned' if there are no examples)."
    ),
}


def _extract_title(markdown: str, fallback: str) -> str:
    """Extract title from Markdown or return fallback."""
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip() or fallback
    return fallback


class SummarizeUseCase:
    """Generate Markdown summaries for lecture transcripts using local LLM."""

    def __init__(
        self,
        *,
        model_name: str | None = None,
        default_style: str = DEFAULT_STYLE,
        max_retries: int = DEFAULT_MAX_RETRIES,
    ) -> None:
        self._model_name = model_name
        self.default_style = default_style
        self._max_retries = max_retries

    async def summarize(
        self,
        transcript_text: str,
        *,
        style: str | None = None,
        title: str | None = None,
    ) -> SummaryData:
        resolved_style = style or self.default_style
        if resolved_style not in STYLE_PROMPTS:
            resolved_style = "outline"

        prompt = f"""Summarize this lecture transcript as Markdown {resolved_style}:

{STYLE_PROMPTS[resolved_style]}

Transcript:
---
{transcript_text}
---

Markdown response:"""

        try:
            markdown = await _summarize_via_lmstudio(
                prompt,
                model_name=self._model_name,
            )
        except Exception as exc:  # noqa: BLE001 - mapped to domain error below
            raise TranscribeError(
                f"Summarization failed: {exc}",
                error_type="RATE_LIMIT" if isinstance(exc, httpx.HTTPStatusError) else "SUMMARY_ERROR",
                retry_count=self._max_retries,
            ) from exc

        fallback_title = title or "Lecture summary"
        return SummaryData(
            filepath=title or "",
            title=_extract_title(markdown, fallback_title),
            markdown=markdown,
            style=resolved_style,
        )


async def _summarize_via_lmstudio(
    prompt: str,
    *,
    model_name: str | None = None,
) -> str:
    """Send the transcript to a local LLM and return Markdown summary."""

    async with httpx.AsyncClient(timeout=300.0) as client:
        # Get model name (defaults to qwen/qwen3.5-9b if not specified)
        resolved_model = model_name or "qwen/qwen3.5-9b"
        
        # API endpoint - base URL comes from environment, then /chat/completions
        api_base = os.environ.get("SUMMARY_API_URL", "http://localhost:1234/v1")
        response = await client.post(
            f"{api_base}/chat/completions",
            json={
                "model": resolved_model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are an expert note-taker for university lectures. "
                            "Summarize the transcript faithfully: keep technical terms, "
                            "formulas and names intact, do not invent facts, "
                            "and answer only with the requested Markdown format."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
            },
        )

    if response.status_code != 200:
        error = response.json().get("error", {})
        message = error.get("message") or f"API call failed with status {response.status_code}"
        raise APIKeyNotFoundError(f"{message} (status: {response.status_code})")

    completion = response.json()["choices"][0]["message"]
    return (completion.content or "").strip()
