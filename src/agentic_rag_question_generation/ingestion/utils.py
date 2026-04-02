"""Helpers for deterministic ingestion behavior."""

from __future__ import annotations

import re
from pathlib import Path


def slugify_identifier(value: str) -> str:
    """Return a filesystem and identifier friendly slug."""

    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return normalized or "segment"


def default_document_id(source_path: Path) -> str:
    """Create a stable document identifier from a source path."""

    return slugify_identifier(source_path.stem)


def srt_timestamp_to_seconds(value: str) -> float:
    """Convert an SRT timestamp to total seconds."""

    hours, minutes, seconds, milliseconds = re.split(r"[:,.]", value)
    return (
        (int(hours) * 3600)
        + (int(minutes) * 60)
        + int(seconds)
        + (int(milliseconds) / 1000)
    )


def build_chunk_id(document_id: str, lesson_id: str | None, position: int) -> str:
    """Build a stable chunk identifier."""

    lesson_fragment = slugify_identifier(lesson_id or "root")
    return f"{document_id}::" f"{lesson_fragment}::" f"{position:04d}"
