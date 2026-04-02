from __future__ import annotations

from agentic_rag_question_generation.core.contracts import TranscriptChunk
from agentic_rag_question_generation.core.enums import ProviderMode, SourceContentType
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.db.repositories import (
    DocumentRepository,
    TranscriptRepository,
)
from agentic_rag_question_generation.infra.adapters import MockEmbeddingAdapter
from agentic_rag_question_generation.ingestion.indexing_service import IndexingService
from agentic_rag_question_generation.ingestion.models import IndexingResult
from agentic_rag_question_generation.retrieval.tools import EmbeddingTool


def _build_indexing_result() -> IndexingResult:
    chunks = [
        TranscriptChunk(
            chunk_id="chunk-1",
            document_id="doc-5",
            course_id="course-789",
            module_id="module-8",
            lesson_id="lesson-3",
            source_type="txt",
            text="Balanced trees keep insertion depth predictable.",
            position=0,
            language="en",
        ),
        TranscriptChunk(
            chunk_id="chunk-2",
            document_id="doc-5",
            course_id="course-789",
            module_id="module-8",
            lesson_id="lesson-3",
            source_type="txt",
            text="AVL rotations rebalance the tree after updates.",
            position=1,
            language="en",
        ),
    ]
    return IndexingResult(
        document_id="doc-5",
        source_type=SourceContentType.TXT,
        source_uri="C:/content/doc-5.txt",
        document_metadata={
            "course_id": "course-789",
            "module_id": "module-8",
            "lesson_id": "lesson-3",
            "language": "en",
            "source_path": "C:/content/doc-5.txt",
            "chunk_count": 2,
        },
        raw_segment_count=2,
        normalized_segment_count=2,
        chunks=chunks,
    )


def test_indexing_service_indexes_chunks_with_configured_mock_provider(
    db_session_manager,
) -> None:
    service = IndexingService(
        settings=Settings(
            provider_mode=ProviderMode.MOCK,
            qdrant_url=":memory:",
            qdrant_collection_name="offline_indexing_chunks",
            embedding_vector_size=7,
        ),
        document_repository=DocumentRepository(db_session_manager),
        transcript_repository=TranscriptRepository(db_session_manager),
    )

    result = service.index_document(_build_indexing_result())

    assert isinstance(service.embedding_tool, EmbeddingTool)
    assert isinstance(service.embedding_tool.provider, MockEmbeddingAdapter)
    assert service.embedding_tool.provider.dimension == 7
    assert result.chunk_count == 2
    assert result.embedding_count == 2
    assert result.vector_collection_name == "offline_indexing_chunks"

    document = DocumentRepository(db_session_manager).get_document("doc-5")
    chunks = TranscriptRepository(db_session_manager).list_chunks(
        course_id="course-789",
        module_id="module-8",
        lesson_id="lesson-3",
    )
    query_results = service.vector_store.query_by_vector(
        service.embedding_tool.embed_query("Balanced trees keep insertion depth predictable."),
        filters={"course_id": "course-789", "document_id": "doc-5"},
        limit=1,
    )

    assert document is not None
    assert document["course_id"] == "course-789"
    assert [chunk.chunk_id for chunk in chunks] == ["chunk-1", "chunk-2"]
    assert [chunk.chunk_id for chunk in query_results] == ["chunk-1"]
