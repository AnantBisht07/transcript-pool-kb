from __future__ import annotations

from types import SimpleNamespace

import pytest
from qdrant_client.http import models as qdrant_models

from agentic_rag_question_generation.core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    TranscriptChunk,
)
from agentic_rag_question_generation.infra.adapters import (
    BGEEmbeddingAdapter,
    BGERerankAdapter,
    InMemoryDuplicateDetectionAdapter,
    MockEmbeddingAdapter,
    MockGenerationAdapter,
    MockRerankAdapter,
    QdrantAdapter,
    VLLMGenerationAdapter,
)


def _build_chunk(*, chunk_id: str, text: str, position: int = 0) -> TranscriptChunk:
    return TranscriptChunk(
        chunk_id=chunk_id,
        document_id="doc-1",
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        source_type="txt",
        text=text,
        position=position,
        language="en",
        metadata={"section": "intro"},
    )


def test_mock_embedding_adapter_returns_deterministic_vectors() -> None:
    adapter = MockEmbeddingAdapter(dimension=6)

    embeddings = adapter.embed_texts(
        [
            "Balanced trees keep lookup time predictable.",
            "Graphs connect nodes with edges.",
            "Balanced trees keep lookup time predictable.",
        ]
    )

    assert len(embeddings) == 3
    assert all(len(vector) == 6 for vector in embeddings)
    assert embeddings[0] == pytest.approx(embeddings[2])
    assert embeddings[0] != embeddings[1]
    assert sum(abs(component) for component in embeddings[0]) > 0


def test_bge_embedding_adapter_is_a_placeholder() -> None:
    adapter = BGEEmbeddingAdapter(
        endpoint_url="http://localhost:8002",
        model_name="bge-m3",
        timeout_seconds=15.0,
    )

    with pytest.raises(NotImplementedError):
        adapter.embed_texts(["Balanced trees keep lookup time predictable."])


def test_mock_rerank_adapter_orders_by_query_overlap() -> None:
    adapter = MockRerankAdapter()
    chunks = [
        _build_chunk(chunk_id="chunk-1", text="Graphs connect nodes.", position=1),
        _build_chunk(
            chunk_id="chunk-2",
            text="Balanced trees keep lookup time predictable.",
            position=0,
        ),
    ]

    reranked = adapter.rerank("balanced trees lookup", chunks)

    assert [chunk.chunk_id for chunk in reranked] == ["chunk-2", "chunk-1"]


def test_bge_rerank_adapter_is_a_placeholder() -> None:
    adapter = BGERerankAdapter(
        endpoint_url="http://localhost:8003",
        model_name="bge-reranker",
        timeout_seconds=15.0,
    )

    with pytest.raises(NotImplementedError):
        adapter.rerank(
            "balanced trees",
            [_build_chunk(chunk_id="chunk-1", text="Balanced trees.", position=0)],
        )


def test_mock_generation_adapter_returns_schema_valid_questions() -> None:
    adapter = MockGenerationAdapter()

    questions = adapter.generate_questions(
        request=GenerationRequest(
            course_id="course-123",
            module_id="module-1",
            lesson_id="lesson-1",
            question_count=2,
            question_types=["mcq", "short_answer"],
            difficulty="medium",
        ),
        context=ContextPackage(
            course_id="course-123",
            module_id="module-1",
            lesson_id="lesson-1",
            retrieval_query="balanced trees",
            selected_chunk_ids=["chunk-1"],
            context_text="[chunk-1] Balanced trees keep lookup time predictable.",
            token_count=7,
        ),
    )

    assert len(questions) == 2
    assert {question.question_type for question in questions} == {"mcq", "short_answer"}
    assert all(question.source_chunk_ids == ["chunk-1"] for question in questions)


def test_duplicate_detection_adapter_flags_exact_duplicates() -> None:
    provider = InMemoryDuplicateDetectionAdapter(similarity_threshold=0.8)
    first = GeneratedQuestion(
        question_type="short_answer",
        question="What do balanced trees improve?",
        answer="They improve lookup performance.",
        explanation="Balanced trees keep lookup depth predictable in the lesson.",
        difficulty="medium",
        source_chunk_ids=["chunk-1"],
        course_id="course-123",
    )
    second = GeneratedQuestion(
        question_type="short_answer",
        question="What do balanced trees improve?",
        answer="They improve lookup performance.",
        explanation="Balanced trees keep lookup depth predictable in the lesson.",
        difficulty="medium",
        source_chunk_ids=["chunk-1"],
        course_id="course-123",
    )

    duplicates = provider.find_duplicates([first, second])

    assert duplicates == [str(second.question_id)]


def test_vllm_generation_adapter_is_a_placeholder() -> None:
    adapter = VLLMGenerationAdapter(
        endpoint_url="http://localhost:8001/v1",
        model_name="qwen",
        timeout_seconds=15.0,
    )

    with pytest.raises(NotImplementedError):
        adapter.generate_questions(
            GenerationRequest(course_id="course-123"),
            ContextPackage(course_id="course-123"),
        )


def test_qdrant_adapter_upserts_payload_and_queries_by_vector(qdrant_client) -> None:
    chunks = [
        _build_chunk(
            chunk_id="chunk-1",
            text="Balanced trees keep lookup time predictable.",
            position=0,
        ),
        _build_chunk(
            chunk_id="chunk-2",
            text="Graphs connect nodes with weighted edges.",
            position=1,
        ),
    ]
    embeddings = MockEmbeddingAdapter(dimension=8).embed_texts([chunk.text for chunk in chunks])
    adapter = QdrantAdapter(collection_name="phase5_chunks", client=qdrant_client)

    adapter.upsert_chunks(chunks, embeddings)

    results = adapter.query_by_vector(
        embeddings[0],
        filters={"course_id": "course-123", "lesson_id": "lesson-1"},
        limit=2,
    )

    assert results[0].chunk_id == "chunk-1"

    records, _ = qdrant_client.scroll(
        collection_name="phase5_chunks",
        limit=10,
        with_payload=True,
        with_vectors=False,
    )
    payload_by_chunk_id = {
        str(record.payload["chunk_id"]): dict(record.payload or {})
        for record in records
        if record.payload is not None
    }

    assert {"course_id", "module_id", "lesson_id", "chunk_id", "document_id"} <= set(
        payload_by_chunk_id["chunk-1"]
    )
    assert payload_by_chunk_id["chunk-1"]["course_id"] == "course-123"
    assert payload_by_chunk_id["chunk-1"]["document_id"] == "doc-1"


def test_qdrant_adapter_uses_http_search_for_remote_clients() -> None:
    chunk = _build_chunk(
        chunk_id="chunk-remote",
        text="Remote clients should use the compatibility search path.",
        position=3,
    )
    payload = QdrantAdapter._chunk_to_payload(chunk)

    class SearchApiStub:
        def __init__(self) -> None:
            self.calls: list[tuple[str, qdrant_models.SearchRequest]] = []

        def search_points(
            self,
            *,
            collection_name: str,
            search_request: qdrant_models.SearchRequest,
        ) -> SimpleNamespace:
            self.calls.append((collection_name, search_request))
            return SimpleNamespace(
                result=[
                    qdrant_models.ScoredPoint(
                        id="remote-point",
                        version=1,
                        score=0.99,
                        payload=payload,
                    )
                ]
            )

    class RemoteClientStub:
        def __init__(self) -> None:
            self._client = SimpleNamespace(http=SimpleNamespace(search_api=SearchApiStub()))

        def collection_exists(self, collection_name: str) -> bool:
            return collection_name == "phase5_remote_chunks"

    client = RemoteClientStub()
    adapter = QdrantAdapter(collection_name="phase5_remote_chunks", client=client)  # type: ignore[arg-type]

    results = adapter.query_by_vector(
        [0.5, 0.25, -0.5],
        filters={"course_id": "course-123", "lesson_id": "lesson-1"},
        limit=2,
    )

    assert [result.chunk_id for result in results] == ["chunk-remote"]
    assert len(client._client.http.search_api.calls) == 1
    collection_name, search_request = client._client.http.search_api.calls[0]
    assert collection_name == "phase5_remote_chunks"
    assert search_request.limit == 2
    assert search_request.vector == [0.5, 0.25, -0.5]
