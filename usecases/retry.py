"""Shared error types and retry helper for transient API failures."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from typing import TypeVar

import openai

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Errors that are worth retrying: throttling and transport hiccups.
TRANSIENT_ERRORS: tuple[type[BaseException], ...] = (
    openai.RateLimitError,
    openai.APIConnectionError,
    openai.APITimeoutError,
    openai.InternalServerError,
)


def is_rate_limit(exc: BaseException) -> bool:
    """Return True when the failure is throttling (HTTP 429)."""
    return isinstance(exc, openai.RateLimitError)


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    *,
    max_retries: int,
    on_error: Callable[[BaseException, int], None] | None = None,
) -> T:
    """Run ``operation`` with exponential backoff (2 ** attempt seconds).

    A total of ``max_retries`` attempts are made. Non-transient errors are
    propagated immediately. ``on_error`` is called after every failed attempt
    with the exception and the number of attempts performed so far.
    """
    attempts = max(1, max_retries)
    last_error: BaseException | None = None

    for attempt in range(attempts):
        try:
            return await operation()
        except TRANSIENT_ERRORS as exc:
            last_error = exc
            logger.warning(
                "Attempt %s/%s failed with %s: %s",
                attempt + 1,
                attempts,
                type(exc).__name__,
                exc,
            )
            if on_error is not None:
                on_error(exc, attempt + 1)
            if attempt == attempts - 1:
                break
            delay = 2**attempt
            logger.info("Retrying in %ss", delay)
            await asyncio.sleep(delay)

    assert last_error is not None  # noqa: S101 - only reachable after a failure
    raise last_error
