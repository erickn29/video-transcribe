"""Transcription use case: local Whisper-large-v3 inference via faster-whisper.

Audio/video decoding is done with FFmpeg (piped as raw float32 PCM), which
avoids torchaudio's torchcodec dependency (not supported on Windows).

Inference uses CTranslate2 (faster-whisper) with a local model converted from
the openai/whisper-large-v3 checkpoint. Long media files are processed in
10-minute blocks with resumable checkpoints.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

# CUDA 12/13 cuBLASLt may use AVX-512 host code paths on some GEMMs. CPUs
# without AVX-512 enabled (or hypervisors hiding it) crash with
# STATUS_ILLEGAL_INSTRUCTION (0xC000001D). Bit 0 of this mask disables the
# AVX-512 code paths; must be set before cuBLASLt is first loaded.
os.environ.setdefault("CUBLASLT_DISABLE_CPU_INSTRUCTIONS_MASK", "1")


def _register_cuda_dll_dirs() -> None:
    """Make pip-installed CUDA 12 DLLs (cuBLAS, cuDNN) visible on Windows."""
    if os.name != "nt":
        return
    nvidia_root = Path(sys.prefix) / "Lib" / "site-packages" / "nvidia"
    dirs = [nvidia_root / "cublas" / "bin", nvidia_root / "cudnn" / "bin"]
    existing = [str(d) for d in dirs if d.is_dir()]
    if not existing:
        return
    path_entries = os.environ.get("PATH", "").split(os.pathsep)
    for directory in existing:
        if directory not in path_entries:
            path_entries.insert(0, directory)
        try:
            os.add_dll_directory(directory)
        except (AttributeError, OSError):
            pass
    os.environ["PATH"] = os.pathsep.join(path_entries)


_register_cuda_dll_dirs()

import numpy as np

logger = logging.getLogger(__name__)

SAMPLE_RATE = 16000
DEFAULT_MODEL_ID = "large-v3"
DEFAULT_CT2_MODEL_DIR = Path.home() / ".cache" / "faster-whisper-large-v3-ct2"
BLOCK_SECONDS = 600  # 10-minute blocks for progress + resumable checkpoints
DEFAULT_BATCH_SIZE = 4


class TranscribeError(Exception):
    """Raised when a media file cannot be transcribed."""

    def __init__(
        self,
        message: str,
        *,
        error_type: str = "TRANSCRIBE_ERROR",
        retry_count: int = 0,
    ) -> None:
        super().__init__(message)
        self.error_type = error_type
        self.retry_count = retry_count


def _resolve_device(device: str | None) -> str:
    """Resolve preferred device, falling back to CPU when CUDA is unavailable."""
    requested = (device or "auto").lower().strip()
    if requested in ("cuda", "gpu"):
        if _cuda_available():
            return "cuda"
        logger.warning("CUDA requested but not available - falling back to CPU")
        return "cpu"
    if requested == "cpu":
        return "cpu"
    return "cuda" if _cuda_available() else "cpu"


def _cuda_available() -> bool:
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:  # noqa: BLE001 - missing ctranslate2/CUDA means CPU
        return False


def _decode_audio(path: Path, sample_rate: int = SAMPLE_RATE) -> np.ndarray:
    """Decode any audio/video file to mono float32 PCM via FFmpeg."""
    if not path.exists():
        raise TranscribeError(f"File not found: {path}", error_type="FILE_NOT_FOUND")

    cmd = [
        "ffmpeg",
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-f",
        "f32le",
        "-acodec",
        "pcm_f32le",
        "-",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, check=False)
    except FileNotFoundError as exc:
        raise TranscribeError(
            "FFmpeg is not installed or not in PATH. Install FFmpeg to decode audio.",
            error_type="FFMPEG_NOT_FOUND",
        ) from exc

    if proc.returncode != 0:
        stderr = proc.stderr.decode("utf-8", errors="ignore").strip()
        raise TranscribeError(
            f"FFmpeg failed to decode {path}: {stderr[:500]}",
            error_type="AUDIO_LOAD_ERROR",
        )

    audio = np.frombuffer(proc.stdout, dtype=np.float32)
    if audio.size == 0:
        raise TranscribeError(
            f"No audio stream found in {path}",
            error_type="AUDIO_LOAD_ERROR",
        )
    return audio


_HALLUCINATION_PATTERNS = (
    re.compile(
        r"(?:Субтитры\s+(?:создавал|создал|подогнал)|Добавил\s+субтитры)\s+"
        r"(?:DimaTorzok|«Симон»|\"Симон\")\s*",
        re.IGNORECASE,
    ),
    re.compile(r"Продолжение\s+следует[.…]*\s*", re.IGNORECASE),
)


def _clean_transcript_text(text: str) -> str:
    """Strip known Whisper hallucination boilerplate produced on silence/music."""
    cleaned = text.strip()
    if not cleaned:
        return ""
    for pattern in _HALLUCINATION_PATTERNS:
        cleaned = pattern.sub(" ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if not cleaned:
        return ""
    sentences = [s.strip() for s in re.split(r"(?<=[.!?…])\s+", cleaned) if s.strip()]
    if len(sentences) >= 3 and len(set(sentences)) == 1:
        return ""
    return cleaned


# ------------------------------------------------------------------ checkpoints
def _checkpoint_path(path: Path) -> Path:
    stat = path.stat()
    key = hashlib.sha1(
        f"{path.resolve()}|{stat.st_size}|{stat.st_mtime_ns}".encode("utf-8")
    ).hexdigest()
    cache_dir = Path(tempfile.gettempdir()) / "video_transcriber_checkpoints"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / f"{key}.json"


def _load_checkpoint(path: Path) -> dict[int, str]:
    cp = _checkpoint_path(path)
    if not cp.exists():
        return {}
    try:
        data = json.loads(cp.read_text(encoding="utf-8"))
        return {int(k): str(v) for k, v in data.get("blocks", {}).items()}
    except Exception:  # noqa: BLE001 - corrupted cache should not break run
        logger.warning("Could not read checkpoint %s - starting fresh", cp)
        return {}


def _save_checkpoint(path: Path, blocks: dict[int, str]) -> None:
    cp = _checkpoint_path(path)
    tmp = cp.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {"blocks": {str(k): v for k, v in blocks.items()}},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    tmp.replace(cp)


def _remove_checkpoint(path: Path) -> None:
    try:
        _checkpoint_path(path).unlink(missing_ok=True)
    except OSError:  # pragma: no cover - best effort cleanup
        pass


class TranscribeUseCase:
    """Transcribe audio/video files using local Whisper-large-v3 model."""

    def __init__(
        self,
        *,
        device: str | None = None,
        language: str | None = None,
        model_id: str | None = None,
        batch_size: int = DEFAULT_BATCH_SIZE,
    ) -> None:
        self._device = _resolve_device(device)
        self._language = (language or "").strip() or None
        if self._language in ("auto", "detect"):
            self._language = None
        env_model = os.environ.get("TRANSCRIBE_MODEL_DIR", "").strip()
        if model_id:
            self._model_id = model_id
        elif env_model:
            self._model_id = env_model
        elif DEFAULT_CT2_MODEL_DIR.is_dir():
            self._model_id = str(DEFAULT_CT2_MODEL_DIR)
        else:
            self._model_id = DEFAULT_MODEL_ID
        self._batch_size = batch_size

        self._asr_pipeline: Any | None = None
        self._load_lock = asyncio.Lock()
        self._infer_lock = threading.Lock()

    # ------------------------------------------------------------------ model
    def _load_asr_pipeline(self) -> None:
        if self._asr_pipeline is not None:
            return

        from faster_whisper import WhisperModel

        compute_type = "float16" if self._device.startswith("cuda") else "int8"
        local_only = Path(self._model_id).is_dir()
        logger.info(
            "Loading Whisper (faster-whisper) model=%s on %s (compute_type=%s)...",
            self._model_id,
            self._device,
            compute_type,
        )
        self._asr_pipeline = WhisperModel(
            self._model_id,
            device=self._device,
            compute_type=compute_type,
            local_files_only=local_only,
        )

    async def _ensure_model(self) -> None:
        if self._asr_pipeline is not None:
            return
        async with self._load_lock:
            if self._asr_pipeline is None:
                started = time.monotonic()
                await asyncio.to_thread(self._load_asr_pipeline)
                logger.info(
                    "Whisper model ready in %.1fs", time.monotonic() - started
                )

    # ------------------------------------------------------------- transcribe
    def _transcribe_chunk(self, chunk: np.ndarray) -> str:
        assert self._asr_pipeline is not None
        segments, _info = self._asr_pipeline.transcribe(
            chunk,
            language=self._language,
            task="transcribe",
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        parts = [segment.text.strip() for segment in segments]
        return _clean_transcript_text(" ".join(part for part in parts if part))

    def _transcribe_sync(self, path: Path) -> str:
        assert self._asr_pipeline is not None
        started = time.monotonic()
        logger.info("Decoding audio: %s", path)
        audio = _decode_audio(path)
        duration = len(audio) / SAMPLE_RATE
        logger.info(
            "Decoded %.1f s (%.1f min) in %.1fs",
            duration,
            duration / 60.0,
            time.monotonic() - started,
        )

        block_samples = BLOCK_SECONDS * SAMPLE_RATE
        total_blocks = max(1, (len(audio) + block_samples - 1) // block_samples)
        blocks = _load_checkpoint(path)

        with self._infer_lock:
            for index in range(total_blocks):
                if index in blocks:
                    logger.info(
                        "Block %d/%d restored from checkpoint", index + 1, total_blocks
                    )
                    continue

                start = index * block_samples
                end = min(len(audio), start + block_samples)
                chunk = audio[start:end]
                block_started = time.monotonic()

                text = self._transcribe_chunk(chunk)
                blocks[index] = text
                _save_checkpoint(path, blocks)

                block_duration = len(chunk) / SAMPLE_RATE
                elapsed = max(time.monotonic() - block_started, 0.001)
                logger.info(
                    "Block %d/%d done in %.1fs (%.2fx real-time), %d chars",
                    index + 1,
                    total_blocks,
                    elapsed,
                    block_duration / elapsed,
                    len(text),
                )

        text = "\n\n".join(
            blocks[i].strip() for i in range(total_blocks) if blocks.get(i, "").strip()
        )
        _remove_checkpoint(path)
        logger.info(
            "Transcription finished in %.1fs (%d chars)",
            time.monotonic() - started,
            len(text),
        )
        return text.strip()

    async def transcribe(self, video_path: str) -> dict[str, str]:
        """Transcribe a media file and return {'filepath', 'text'}."""
        await self._ensure_model()
        try:
            text = await asyncio.to_thread(self._transcribe_sync, Path(video_path))
        except TranscribeError:
            raise
        except Exception as exc:  # noqa: BLE001 - normalize all failures
            raise TranscribeError(str(exc)) from exc
        return {"filepath": video_path, "text": text}


class TranscriptionResult:
    """Result of a single transcription."""

    def __init__(self, filepath: str, text: str) -> None:
        self.filepath = filepath
        self.text = text
