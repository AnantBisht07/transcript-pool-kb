from __future__ import annotations

from agentic_rag_question_generation.agent.context_critic import ContextCritic
from agentic_rag_question_generation.agent.retrieval import RetrievalAgent
from agentic_rag_question_generation.core.contracts import (
    ContextPackage,
    GenerationRequest,
    TranscriptChunk,
)
from agentic_rag_question_generation.core.enums import ContextCritiqueDecision
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.infra.adapters import (
    MockEmbeddingAdapter,
    MockRerankAdapter,
    QdrantAdapter,
)
from agentic_rag_question_generation.retrieval.models import ContextCritiqueResult
from agentic_rag_question_generation.retrieval.service import RetrievalService
from agentic_rag_question_generation.retrieval.tools import (
    ContextBuilder,
    EmbeddingTool,
    RerankTool,
    RetrievalTool,
)


def _build_chunk(
    *,
    chunk_id: str,
    text: str,
    course_id: str = "course-456",
    module_id: str | None = "module-2",
    lesson_id: str | None = "lesson-4",
    position: int,
) -> TranscriptChunk:
    return TranscriptChunk(
        chunk_id=chunk_id,
        document_id="doc-2",
        course_id=course_id,
        module_id=module_id,
        lesson_id=lesson_id,
        source_type="txt",
        text=text,
        position=position,
        language="en",
    )


def _build_service(qdrant_client, *, settings: Settings | None = None) -> RetrievalService:
    embedding_tool = EmbeddingTool(provider=MockEmbeddingAdapter(dimension=8))
    vector_store = QdrantAdapter(collection_name="retrieval_phase6", client=qdrant_client)
    retrieval_tool = RetrievalTool(vector_store=vector_store, embedding_tool=embedding_tool)
    return RetrievalService(
        retrieval_tool=retrieval_tool,
        rerank_tool=RerankTool(provider=MockRerankAdapter()),
        context_builder=ContextBuilder(token_budget=(settings or Settings()).context_token_budget),
        settings=settings or Settings(),
    )


def test_retrieval_tool_embeds_and_filters_by_metadata(qdrant_client) -> None:
    service = _build_service(qdrant_client)
    chunks = [
        _build_chunk(
            chunk_id="chunk-a",
            text="Balanced trees stay shallow and keep lookups fast.",
            lesson_id="lesson-4",
            position=0,
        ),
        _build_chunk(
            chunk_id="chunk-b",
            text="Balanced trees also simplify reasoning about rotations.",
            lesson_id="lesson-5",
            position=1,
        ),
    ]
    embeddings = service.retrieval_tool.embedding_tool.embed_chunks(chunks)
    service.retrieval_tool.vector_store.upsert_chunks(chunks, embeddings)

    results = service.retrieval_tool.retrieve(
        "balanced trees",
        filters={"course_id": "course-456", "lesson_id": "lesson-4"},
        limit=5,
    )

    assert [chunk.chunk_id for chunk in results] == ["chunk-a"]


def test_retrieval_service_normalizes_query_and_reranks_candidates(qdrant_client) -> None:
    settings = Settings(retrieval_candidate_limit=3, context_token_budget=50)
    service = _build_service(qdrant_client, settings=settings)
    chunks = [
        _build_chunk(chunk_id="chunk-a", text="Graphs connect nodes with edges.", position=1),
        _build_chunk(
            chunk_id="chunk-b",
            text="Balanced trees keep lookup time predictable.",
            position=0,
        ),
    ]
    embeddings = service.retrieval_tool.embedding_tool.embed_chunks(chunks)
    service.retrieval_tool.vector_store.upsert_chunks(chunks, embeddings)

    evidence = service.retrieve_candidates(
        GenerationRequest(
            course_id="course-456",
            module_id="module-2",
            lesson_id="lesson-4",
        ),
        query_override="  Balanced   TREES  ",
    )

    assert evidence.retrieval_query == "balanced trees"
    assert evidence.applied_filters == {
        "course_id": "course-456",
        "module_id": "module-2",
        "lesson_id": "lesson-4",
    }
    assert [chunk.chunk_id for chunk in evidence.reranked_chunks] == ["chunk-b", "chunk-a"]


def test_retrieval_agent_applies_broader_retry_recommendations(qdrant_client) -> None:
    service = _build_service(qdrant_client, settings=Settings(retrieval_candidate_limit=5))
    agent = RetrievalAgent(service=service)
    chunks = [
        _build_chunk(
            chunk_id="chunk-a",
            text="Balanced trees keep lookup time predictable.",
            lesson_id="lesson-4",
            position=0,
        ),
        _build_chunk(
            chunk_id="chunk-b",
            text="Balanced trees can require rotations after updates.",
            lesson_id="lesson-5",
            position=1,
        ),
    ]
    embeddings = service.retrieval_tool.embedding_tool.embed_chunks(chunks)
    service.retrieval_tool.vector_store.upsert_chunks(chunks, embeddings)

    evidence = agent.retrieve_candidates(
        GenerationRequest(
            course_id="course-456",
            module_id="module-2",
            lesson_id="lesson-4",
        ),
        query_override="balanced trees",
        critique_result=ContextCritiqueResult(
            decision=ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL,
            recommended_filters={"lesson_id": None},
        ),
    )

    assert evidence.applied_filters == {"course_id": "course-456", "module_id": "module-2"}
    assert {chunk.chunk_id for chunk in evidence.reranked_chunks} == {"chunk-a", "chunk-b"}


def test_context_builder_constructs_deduplicated_context_package() -> None:
    builder = ContextBuilder(token_budget=16)
    context = builder.build(
        course_id="course-456",
        module_id="module-2",
        lesson_id="lesson-4",
        query="balanced trees rotations",
        chunks=[
            _build_chunk(
                chunk_id="chunk-a",
                text="Balanced trees keep lookups fast. Rotations restore balance.",
                position=0,
            ),
            _build_chunk(
                chunk_id="chunk-b",
                text="Rotations restore balance. AVL trees remain height-balanced.",
                position=1,
            ),
        ],
    )

    assert context.retrieval_query == "balanced trees rotations"
    assert context.selected_chunk_ids == ["chunk-a", "chunk-b"]
    assert context.token_count <= 16
    assert context.context_text.count("Rotations restore balance.") == 1
    assert "[chunk-a]" in context.context_text
    assert "[chunk-b]" in context.context_text


def test_context_critic_returns_sufficient_for_grounded_context() -> None:
    critic = ContextCritic(
        settings=Settings(
            context_min_chunk_count=2,
            context_min_token_count=8,
            context_token_budget=40,
            context_narrowing_budget_ratio=0.9,
            context_max_redundancy_ratio=0.5,
        )
    )

    result = critic.critique(
        ContextPackage(
            course_id="course-456",
            module_id="module-2",
            lesson_id="lesson-4",
            retrieval_query="balanced trees rotations",
            selected_chunk_ids=["chunk-a", "chunk-b"],
            context_text=(
                "[chunk-a] Balanced trees keep lookups fast.\n\n"
                "[chunk-b] Rotations restore balance after insertions."
            ),
            token_count=12,
        )
    )

    assert result.decision is ContextCritiqueDecision.SUFFICIENT


def test_context_critic_recommends_retry_outputs() -> None:
    critic = ContextCritic(
        settings=Settings(
            context_min_chunk_count=2,
            context_min_token_count=10,
            context_token_budget=20,
            context_narrowing_budget_ratio=0.8,
            context_max_redundancy_ratio=0.2,
        )
    )

    broader = critic.critique(
        ContextPackage(
            course_id="course-456",
            module_id="module-2",
            lesson_id="lesson-4",
            retrieval_query="balanced trees",
            selected_chunk_ids=["chunk-a"],
            context_text="[chunk-a] Balanced trees keep lookups fast.",
            token_count=6,
        )
    )
    narrower = critic.critique(
        ContextPackage(
            course_id="course-456",
            module_id="module-2",
            lesson_id="lesson-4",
            retrieval_query="balanced trees rotations",
            selected_chunk_ids=["chunk-a", "chunk-b", "chunk-c"],
            context_text=" ".join(["evidence"] * 18),
            token_count=18,
        )
    )
    rewrite = critic.critique(
        ContextPackage(
            course_id="course-456",
            module_id="module-2",
            lesson_id="lesson-4",
            retrieval_query="module lesson medium questions",
            selected_chunk_ids=["chunk-a", "chunk-b"],
            context_text=(
                "[chunk-a] Balanced trees keep lookups fast.\n"
                "[chunk-b] Balanced trees keep lookups fast."
            ),
            token_count=12,
        )
    )

    assert broader.decision is ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL
    assert broader.recommended_filters["lesson_id"] is None
    assert narrower.decision is ContextCritiqueDecision.NEEDS_NARROWER_RETRIEVAL
    assert narrower.recommended_filters["lesson_id"] == "lesson-4"
    assert rewrite.decision is ContextCritiqueDecision.NEEDS_QUERY_REWRITE
    assert rewrite.recommended_query is not None
