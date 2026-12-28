"""Folder scanning use case."""

from __future__ import annotations

import logging
from pathlib import Path

from config.settings import SUPPORTED_EXTENSIONS

logger = logging.getLogger(__name__)


class ScanError(Exception):
    """Raised when the input folder cannot be scanned."""


def scan_folder(folder_path: str, extensions: tuple[str, ...] = SUPPORTED_EXTENSIONS) -> list[str]:
    """Recursively collect media files, oldest first.

    Returns absolute paths sorted by modification time so that lectures are
    processed in the order they were recorded.
    """
    folder = Path(folder_path).expanduser()
    if not folder.is_dir():
        raise ScanError(f"Folder does not exist or is not a directory: {folder}")

    suffixes = {ext.lower() for ext in extensions}
    files: list[Path] = []
    for path in folder.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() in suffixes:
            files.append(path)

    def _mtime(path: Path) -> float:
        try:
            return path.stat().st_mtime
        except OSError:  # pragma: no cover - files disappearing mid-scan
            return 0.0

    files.sort(key=_mtime)
    result = [str(path.resolve()) for path in files]
    logger.debug("Scan of %s found %s media files", folder, len(result))
    return result
