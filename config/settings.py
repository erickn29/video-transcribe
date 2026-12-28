"""Environment-driven settings with pydantic-settings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal, Union

from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()


# Static configuration values (module-level for backward compatibility)
DEFAULT_PARALLEL: int = 3
MIN_PARALLEL: int = 1
MAX_PARALLEL: int = 20
DEFAULT_MAX_RETRIES: int = 3
ESTIMATED_MB_PER_SECOND: float = 0.5
SUPPORTED_EXTENSIONS: tuple[str, ...] = (".mp3", ".mp4", ".wav")
DEFAULT_STYLE: str = "outline"


class Settings(BaseSettings):
    """Configuration settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        extra="ignore",
        env_prefix="VIDEO_",
    )

    # Transcription settings (Whisper large-v3 for local inference)
    TRANSSCRIBE_MODEL_PATH: str | None = None  # Path to Whisper-large-v3 checkpoint
    TRANSCRIBE_DEVICE: Literal["cuda", "cpu", "auto"] = "cuda"
    TRANSCRIBE_LANGUAGE: str = "auto"  # "auto" or Whisper language code (e.g. "ru")
    WHISPER_TASK: str = "transcribe"

    # Summarization settings (local LLM via LMStudio)
    SUMMARY_MODEL_NAME: str = "qwen/qwen3.5-9b"  # Model name in LMStudio
    SUMMARY_API_URL: str = "http://localhost:1234/v1"
    SUMMARY_STREAMING: bool = False

    # API keys (for validation or remote API calls)
    OPENAI_BASE_URL: str | None = None
    VIDEO_API_KEY: str | None = None
    OPENAI_API_KEY: str | None = None

    # Parallel processing and retry config
    DEFAULT_PARALLEL: int = 3
    MIN_PARALLEL: int = 1
    MAX_PARALLEL: int = 20
    DEFAULT_MAX_RETRIES: int = 3

    # Dry-run estimates
    ESTIMATED_MB_PER_SECOND: float = 0.5


def _normalize_device(device_str: str) -> str:
    """Normalize device string from environment or default."""
    if isinstance(device_str, Settings):
        try:
            import torch.cuda
            if torch.cuda.is_available():
                return "cuda"
        except Exception:  # noqa: BLE001 - CUDA not available
            return "cpu"
        return "cpu"
    device = device_str.lower().strip()
    if device in ("cuda", "gpu"):
        return "cuda"
    if device in ("cpu", "mps", "mps_gpu"):
        return "cpu"
    return "cpu"


def load_settings(*, parallel: int | None = None) -> Settings:
    """Load settings from environment and CLI arguments."""
    resolved_parallel = parallel if parallel is not None else DEFAULT_PARALLEL

    video_api_key = os.environ.get("VIDEO_API_KEY")
    openai_api_key = os.environ.get("OPENAI_API_KEY")

    return Settings(
        SUMMARY_MODEL_NAME=os.environ.get("SUMMARY_MODEL_NAME", "qwen/qwen3.5-9b"),
        SUMMARY_API_URL=os.environ.get("SUMMARY_API_URL", "http://localhost:1234/v1"),
        VIDEO_API_KEY=video_api_key,
        OPENAI_API_KEY=openai_api_key,
        TRANSCRIBE_DEVICE=os.environ.get("TRANSCRIBE_DEVICE", "auto"),
        TRANSCRIBE_LANGUAGE=os.environ.get("TRANSCRIBE_LANGUAGE", "auto"),
    )
