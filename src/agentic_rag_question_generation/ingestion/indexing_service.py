"""Vector indexing workflow for normalized transcript chunks."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.interfaces import (
    DocumentRepositoryProtocol,
    TranscriptRepositoryProtocol,
    VectorStoreAdapter,
)
from ..core.settings import Settings, get_settings
from ..infra.factories import build_embedding_provider, build_vector_store
from ..retrieval.tools import EmbeddingTool
from .models import IndexingResult


@dataclass(slots=True)
class IndexedDocumentResult:
    """Summary of a completed vector-indexing pass."""

    document_id: str
    chunk_count: int
    embedding_count: int
    vector_collection_name: str
    stored_chunk_ids: list[str]


@dataclass(slots=True)
class IndexingService:
    """Coordinates embedding generation plus vector and metadata persistence."""

    settings: Settings = field(default_factory=get_settings)
    embedding_tool: EmbeddingTool | None = None
    vector_store: VectorStoreAdapter | None = None
    document_repository: DocumentRepositoryProtocol | None = None
    transcript_repository: TranscriptRepositoryProtocol | None = None

    def __post_init__(self) -> None:
        if self.embedding_tool is None:
            self.embedding_tool = EmbeddingTool(provider=build_embedding_provider(self.settings))
        if self.vector_store is None:
            self.vector_store = build_vector_store(self.settings)

    def index_document(self, indexing_result: IndexingResult) -> IndexedDocumentResult:
        embeddings = self.embedding_tool.embed_chunks(indexing_result.chunks)
        if indexing_result.chunks:
            self.vector_store.upsert_chunks(indexing_result.chunks, embeddings)

        document_scope = self._resolve_document_scope(indexing_result)
        if self.document_repository is not None:
            self.document_repository.add_document(
                document_id=indexing_result.document_id,
                course_id=document_scope["course_id"],
                module_id=document_scope["module_id"],
                lesson_id=document_scope["lesson_id"],
                source_type=indexing_result.source_type,
                source_uri=indexing_result.source_uri,
                metadata=indexing_result.document_metadata,
            )

        if self.transcript_repository is not None and indexing_result.chunks:
            self.transcript_repository.add_chunks(indexing_result.chunks)

        return IndexedDocumentResult(
            document_id=indexing_result.document_id,
            chunk_count=len(indexing_result.chunks),
            embedding_count=len(embeddings),
            vector_collection_name=getattr(
                self.vector_store,
                "collection_name",
                self.settings.qdrant_collection_name,
            ),
            stored_chunk_ids=[chunk.chunk_id for chunk in indexing_result.chunks],
        )

    @staticmethod
    def _resolve_document_scope(indexing_result: IndexingResult) -> dict[str, str | None]:
        first_chunk = indexing_result.chunks[0] if indexing_result.chunks else None
        course_id = _coerce_required_string(
            indexing_result.document_metadata.get("course_id"),
            fallback=first_chunk.course_id if first_chunk is not None else None,
            field_name="course_id",
        )
        return {
            "course_id": course_id,
            "module_id": _coerce_optional_string(
                indexing_result.document_metadata.get("module_id"),
                fallback=first_chunk.module_id if first_chunk is not None else None,
            ),
            "lesson_id": _coerce_optional_string(
                indexing_result.document_metadata.get("lesson_id"),
                fallback=first_chunk.lesson_id if first_chunk is not None else None,
            ),
        }


def _coerce_required_string(
    value: object | None,
    *,
    fallback: str | None,
    field_name: str,
) -> str:
    resolved = _coerce_optional_string(value, fallback=fallback)
    if resolved is None:
        raise ValueError(f"Indexing metadata must include '{field_name}'.")
    return resolved


def _coerce_optional_string(value: object | None, *, fallback: str | None) -> str | None:
    candidate = value if isinstance(value, str) and value else fallback
    return candidate if isinstance(candidate, str) and candidate else None
