"""SQLite persistence for processing metadata."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

DB_FILENAME = ".video_transcriber.db"
SCHEMA_VERSION = 1


def _utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


class VideoRepository:
    """Store processed videos and failures in a local SQLite database."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.ensure_schema()

    @classmethod
    def for_output_dir(cls, output_dir: str | Path) -> VideoRepository:
        return cls(Path(output_dir) / DB_FILENAME)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path, timeout=30)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA foreign_keys=ON")
            yield connection
            connection.commit()
        finally:
            connection.close()

    # ------------------------------------------------------------------ schema
    def ensure_schema(self) -> None:
        """Create tables on first use and apply pending migrations."""
        with self._connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version < 1:
                self._migrate_to_v1(connection)
            if version < SCHEMA_VERSION:
                connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")

    @staticmethod
    def _migrate_to_v1(connection: sqlite3.Connection) -> None:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS videos_processed (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filepath TEXT NOT NULL UNIQUE,
                filename TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'COMPLETED',
                processed_at TEXT NOT NULL,
                summary_path TEXT,
                transcript_path TEXT
            );

            CREATE TABLE IF NOT EXISTS errors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filepath TEXT NOT NULL,
                error_type TEXT NOT NULL,
                error_message TEXT NOT NULL,
                retry_count INTEGER NOT NULL DEFAULT 0,
                failed_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_errors_filepath ON errors(filepath);
            """
        )

    # ------------------------------------------------------------------ writes
    def save_processed(
        self,
        filepath: str,
        summary_path: str | None = None,
        *,
        transcript_path: str | None = None,
        status: str = "COMPLETED",
    ) -> None:
        """Insert or update a successful processing record."""
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO videos_processed
                    (filepath, filename, status, processed_at, summary_path, transcript_path)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(filepath) DO UPDATE SET
                    filename = excluded.filename,
                    status = excluded.status,
                    processed_at = excluded.processed_at,
                    summary_path = excluded.summary_path,
                    transcript_path = excluded.transcript_path
                """,
                (
                    filepath,
                    Path(filepath).name,
                    status,
                    _utc_now(),
                    summary_path,
                    transcript_path,
                ),
            )

    def save_error(
        self,
        filepath: str,
        error_type: str,
        message: str,
        *,
        retry_count: int = 0,
    ) -> None:
        """Record a permanently failed file."""
        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO errors
                    (filepath, error_type, error_message, retry_count, failed_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (filepath, error_type, message, retry_count, _utc_now()),
            )

    # ------------------------------------------------------------------- reads
    def get_progress(self) -> dict[str, int]:
        """Return aggregate counts for the current output directory."""
        with self._connect() as connection:
            processed = connection.execute(
                "SELECT COUNT(*) FROM videos_processed WHERE status = 'COMPLETED'"
            ).fetchone()[0]
            failed = connection.execute("SELECT COUNT(*) FROM errors").fetchone()[0]
        return {
            "completed": int(processed),
            "failed": int(failed),
            "total": int(processed) + int(failed),
        }

    def load_errors(self) -> list[dict[str, object]]:
        """Return all failure rows, newest first."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT filepath, error_type, error_message, retry_count, failed_at
                FROM errors
                ORDER BY failed_at DESC, id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]

    def load_processed(self) -> list[dict[str, object]]:
        """Return all successful processing rows, newest first."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT filepath, filename, status, processed_at, summary_path,
                       transcript_path
                FROM videos_processed
                ORDER BY processed_at DESC, id DESC
                """
            ).fetchall()
        return [dict(row) for row in rows]
