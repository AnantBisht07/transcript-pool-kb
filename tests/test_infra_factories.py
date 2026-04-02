from __future__ import annotations

from agentic_rag_question_generation.apps.dependencies import build_api_services
from agentic_rag_question_generation.core.enums import Environment, ProviderMode
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.infra.adapters import (
    BGEEmbeddingAdapter,
    BGERerankAdapter,
    MockEmbeddingAdapter,
    MockGenerationAdapter,
    MockRerankAdapter,
    VLLMGenerationAdapter,
)
from agentic_rag_question_generation.infra.factories import (
    build_embedding_provider,
    build_generation_provider,
    build_reranker_provider,
)


def test_provider_factories_switch_to_real_providers_in_production_when_unset() -> None:
    settings = Settings(_env_file=None, environment=Environment.PRODUCTION)

    assert isinstance(build_generation_provider(settings), VLLMGenerationAdapter)
    assert isinstance(build_embedding_provider(settings), BGEEmbeddingAdapter)
    assert isinstance(build_reranker_provider(settings), BGERerankAdapter)


def test_provider_factories_allow_explicit_mock_override_in_production() -> None:
    settings = Settings(
        _env_file=None,
        environment=Environment.PRODUCTION,
        provider_mode=ProviderMode.MOCK,
    )

    assert isinstance(build_generation_provider(settings), MockGenerationAdapter)
    assert isinstance(build_embedding_provider(settings), MockEmbeddingAdapter)
    assert isinstance(build_reranker_provider(settings), MockRerankAdapter)


def test_build_api_services_wires_real_providers_in_production_mode(tmp_path) -> None:
    settings = Settings(
        _env_file=None,
        environment=Environment.PRODUCTION,
        database_url=f"sqlite:///{tmp_path / 'production.db'}",
        qdrant_url=":memory:",
        export_directory=tmp_path / "exports",
    )

    services = build_api_services(settings)
    coordinator = services.workflow_service.coordinator

    assert isinstance(coordinator.generation_agent.service.provider, VLLMGenerationAdapter)
    assert isinstance(
        coordinator.retrieval_agent.service.retrieval_tool.embedding_tool.provider,
        BGEEmbeddingAdapter,
    )
    assert isinstance(
        coordinator.retrieval_agent.service.rerank_tool.provider,
        BGERerankAdapter,
    )

    services.dispose()
