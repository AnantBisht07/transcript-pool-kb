"""API dependency construction helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from qdrant_client import QdrantClient

from ..agent.context_critic import ContextCritic
from ..agent.coordinator import CoordinatorAgent
from ..agent.export import ExportAgent
from ..agent.generation import GenerationAgent
from ..agent.ingestion import IngestionAgent
from ..agent.retrieval import RetrievalAgent
from ..agent.validation import ValidationAgent
from ..core.settings import Settings, get_settings
from ..db.repositories import (
    DocumentRepository,
    ExportRepository,
    JobRepository,
    QuestionRepository,
    TranscriptRepository,
    ValidationRepository,
)
from ..db.session import DatabaseSessionManager, build_session_manager
from ..generation.service import GenerationService
from ..generation.tools import ExportTool
from ..generation.workflow_service import GenerationWorkflowService
from ..infra.adapters import InMemoryDuplicateDetectionAdapter, JsonCsvExportAdapter
from ..infra.factories import (
    build_embedding_provider,
    build_generation_provider,
    build_reranker_provider,
    build_vector_store,
)
from ..ingestion.indexing_service import IndexingService
from ..ingestion.service import IngestionService
from ..retrieval.service import RetrievalService
from ..retrieval.tools import ContextBuilder, EmbeddingTool, RerankTool, RetrievalTool
from ..validation.service import ValidationService
from ..validation.tools import DuplicateDetectionTool


@dataclass(slots=True)
class ApiServices:
    """Long-lived runtime dependencies owned by the application."""

    workflow_service: GenerationWorkflowService
    ingestion_agent: IngestionAgent | None = None
    session_manager: DatabaseSessionManager | None = None

    def dispose(self) -> None:
        if self.session_manager is not None:
            self.session_manager.dispose()


def build_api_services(
    settings: Settings | None = None,
    *,
    session_manager: DatabaseSessionManager | None = None,
    qdrant_client: QdrantClient | None = None,
) -> ApiServices:
    resolved_settings = settings or get_settings()
    owns_session_manager = session_manager is None
    resolved_session_manager = session_manager or build_session_manager(
        resolved_settings,
        engine_kwargs=_build_engine_kwargs(resolved_settings),
    )

    if owns_session_manager and resolved_session_manager.engine.dialect.name == "sqlite":
        resolved_session_manager.create_schema()

    document_repository = DocumentRepository(resolved_session_manager)
    transcript_repository = TranscriptRepository(resolved_session_manager)
    job_repository = JobRepository(resolved_session_manager)
    question_repository = QuestionRepository(resolved_session_manager)
    validation_repository = ValidationRepository(resolved_session_manager)
    export_repository = ExportRepository(resolved_session_manager)
    vector_store = build_vector_store(resolved_settings, client=qdrant_client)
    embedding_provider = build_embedding_provider(resolved_settings)
    embedding_tool = EmbeddingTool(provider=embedding_provider)

    retrieval_agent = RetrievalAgent(
        service=RetrievalService(
            retrieval_tool=RetrievalTool(
                vector_store=vector_store,
                embedding_tool=embedding_tool,
            ),
            rerank_tool=RerankTool(provider=build_reranker_provider(resolved_settings)),
            context_builder=ContextBuilder(
                token_budget=resolved_settings.context_token_budget
            ),
            settings=resolved_settings,
        )
    )
    validation_agent = ValidationAgent(
        service=ValidationService(
            duplicate_detection_tool=DuplicateDetectionTool(
                provider=InMemoryDuplicateDetectionAdapter(
                    similarity_threshold=resolved_settings.duplicate_similarity_threshold
                )
            ),
            settings=resolved_settings,
        )
    )
    export_agent = ExportAgent(
        export_tool=ExportTool(formatter=JsonCsvExportAdapter()),
        settings=resolved_settings,
        question_repository=question_repository,
        validation_repository=validation_repository,
        export_repository=export_repository,
    )
    coordinator = CoordinatorAgent(
        retrieval_agent=retrieval_agent,
        context_critic=ContextCritic(settings=resolved_settings),
        generation_agent=GenerationAgent(
            service=GenerationService(
                provider=build_generation_provider(resolved_settings),
                settings=resolved_settings,
            )
        ),
        validation_agent=validation_agent,
        export_agent=export_agent,
        settings=resolved_settings,
        job_repository=job_repository,
    )
    return ApiServices(
        workflow_service=GenerationWorkflowService(
            coordinator=coordinator,
            job_repository=job_repository,
            question_repository=question_repository,
            export_repository=export_repository,
            export_agent=export_agent,
        ),
        session_manager=resolved_session_manager if owns_session_manager else None,
        ingestion_agent=IngestionAgent(
            service=IngestionService(settings=resolved_settings),
            indexing_service=IndexingService(
                settings=resolved_settings,
                embedding_tool=embedding_tool,
                vector_store=vector_store,
                document_repository=document_repository,
                transcript_repository=transcript_repository,
            ),
        ),
    )


def _build_engine_kwargs(settings: Settings) -> dict[str, Any]:
    if settings.database_url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {}
