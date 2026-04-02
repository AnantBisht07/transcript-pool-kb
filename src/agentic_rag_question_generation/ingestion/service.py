"""Offline indexing workflow service."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.interfaces import DocumentRepositoryProtocol, TranscriptRepositoryProtocol
from ..core.settings import Settings, get_settings
from .chunking import LessonAwareChunker
from .loaders import DocumentLoaderRegistry
from .models import IndexingRequest, IndexingResult
from .normalization import TextNormalizer
from .segmentation import LessonAwareSegmenter


@dataclass(slots=True)
class IngestionService:
    """Coordinates the deterministic offline indexing flow."""

    settings: Settings = field(default_factory=get_settings)
    loader_registry: DocumentLoaderRegistry = field(default_factory=DocumentLoaderRegistry)
    normalizer: TextNormalizer = field(default_factory=TextNormalizer)
    segmenter: LessonAwareSegmenter = field(default_factory=LessonAwareSegmenter)
    chunker: LessonAwareChunker | None = None
    document_repository: DocumentRepositoryProtocol | None = None
    transcript_repository: TranscriptRepositoryProtocol | None = None

    def __post_init__(self) -> None:
        if self.chunker is None:
            self.chunker = LessonAwareChunker(
                max_characters=self.settings.indexing_chunk_size_characters
            )

    def ingest(self, request: IndexingRequest) -> IndexingResult:
        loaded_document = self.loader_registry.load(request)
        normalized_document = self.normalizer.normalize_document(loaded_document)

        document_language = (
            request.language
            or normalized_document.language
            or self.settings.default_document_language
        )

        segmented_units = self.segmenter.segment(
            normalized_document,
            default_lesson_id=request.lesson_id,
            detect_lesson_headings=request.lesson_id is None,
        )

        chunks = self.chunker.chunk(
            segmented_units,
            course_id=request.course_id,
            module_id=request.module_id,
            document_id=normalized_document.document_id,
            source_type=normalized_document.source_type,
            default_lesson_id=request.lesson_id,
            default_language=document_language,
        )

        document_metadata = {
            **normalized_document.metadata,
            **request.metadata,
            "course_id": request.course_id,
            "module_id": request.module_id,
            "lesson_id": request.lesson_id,
            "language": document_language,
            "source_path": str(request.source_path),
            "chunk_count": len(chunks),
        }

        if self.document_repository is not None:
            self.document_repository.add_document(
                document_id=normalized_document.document_id,
                course_id=request.course_id,
                module_id=request.module_id,
                lesson_id=request.lesson_id,
                source_type=normalized_document.source_type,
                source_uri=normalized_document.source_uri,
                metadata=document_metadata,
            )

        if self.transcript_repository is not None and chunks:
            self.transcript_repository.add_chunks(chunks)

        return IndexingResult(
            document_id=normalized_document.document_id,
            source_type=normalized_document.source_type,
            source_uri=normalized_document.source_uri,
            document_metadata=document_metadata,
            raw_segment_count=len(loaded_document.segments),
            normalized_segment_count=len(segmented_units),
            chunks=chunks,
        )
