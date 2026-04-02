"""Models used by the offline indexing flow."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..core.contracts import TranscriptChunk
from ..core.enums import SourceContentType


@dataclass(slots=True)
class IndexingRequest:
    """Input contract for offline indexing."""

    source_path: Path
    course_id: str
    module_id: str | None = None
    lesson_id: str | None = None
    document_id: str | None = None
    language: str | None = None
    source_uri: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class SourceSegment:
    """Intermediate parsed segment before chunk construction."""

    text: str
    position: int
    lesson_id: str | None = None
    language: str | None = None
    speaker: str | None = None
    start_timestamp: float | None = None
    end_timestamp: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class LoadedDocument:
    """Parsed document content before normalization and chunking."""

    document_id: str
    source_type: SourceContentType
    source_path: Path
    source_uri: str
    language: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    segments: list[SourceSegment] = field(default_factory=list)


@dataclass(slots=True)
class IndexingResult:
    """Output of the offline indexing flow ready for embeddings."""

    document_id: str
    source_type: SourceContentType
    source_uri: str
    document_metadata: dict[str, Any]
    raw_segment_count: int
    normalized_segment_count: int
    chunks: list[TranscriptChunk]

