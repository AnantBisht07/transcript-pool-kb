"""Config-driven construction helpers for adapters used by services."""

from __future__ import annotations

from qdrant_client import QdrantClient

from ..core.enums import ProviderMode
from ..core.interfaces import (
    EmbeddingProvider,
    GenerationProvider,
    ProviderHealthCheckerProtocol,
    RerankerProvider,
    VectorStoreAdapter,
)
from ..core.settings import Settings, get_settings
from .adapters import (
    BGEEmbeddingAdapter,
    BGERerankAdapter,
    MockEmbeddingAdapter,
    MockGenerationAdapter,
    MockRerankAdapter,
    QdrantAdapter,
    VLLMGenerationAdapter,
)
from .health import HttpProviderHealthChecker


def build_embedding_provider(settings: Settings | None = None) -> EmbeddingProvider:
    """Construct an embedding provider based on the active provider mode."""

    resolved_settings = settings or get_settings()
    if resolved_settings.resolved_provider_mode is ProviderMode.MOCK:
        return MockEmbeddingAdapter(dimension=resolved_settings.embedding_vector_size)
    return BGEEmbeddingAdapter(
        endpoint_url=resolved_settings.embedding_provider_url,
        model_name=resolved_settings.embedding_model_name,
        timeout_seconds=resolved_settings.provider_timeout_seconds,
    )


def build_vector_store(
    settings: Settings | None = None,
    *,
    client: QdrantClient | None = None,
) -> VectorStoreAdapter:
    """Construct the Qdrant-backed vector store adapter."""

    resolved_settings = settings or get_settings()
    return QdrantAdapter(
        collection_name=resolved_settings.qdrant_collection_name,
        url=resolved_settings.qdrant_url,
        client=client,
    )


def build_reranker_provider(settings: Settings | None = None) -> RerankerProvider:
    """Construct a reranker provider based on the active provider mode."""

    resolved_settings = settings or get_settings()
    if resolved_settings.resolved_provider_mode is ProviderMode.MOCK:
        return MockRerankAdapter()
    return BGERerankAdapter(
        endpoint_url=resolved_settings.reranker_provider_url,
        model_name=resolved_settings.reranker_model_name,
        timeout_seconds=resolved_settings.provider_timeout_seconds,
    )


def build_generation_provider(settings: Settings | None = None) -> GenerationProvider:
    """Construct a generation provider based on the active provider mode."""

    resolved_settings = settings or get_settings()
    if resolved_settings.resolved_provider_mode is ProviderMode.MOCK:
        return MockGenerationAdapter()
    return VLLMGenerationAdapter(
        endpoint_url=resolved_settings.generation_provider_url,
        model_name=resolved_settings.generation_model_name,
        timeout_seconds=resolved_settings.provider_timeout_seconds,
    )


def build_provider_health_checker(
    settings: Settings | None = None,
) -> ProviderHealthCheckerProtocol:
    """Construct a provider connectivity checker for health endpoints."""

    resolved_settings = settings or get_settings()
    return HttpProviderHealthChecker(settings=resolved_settings)
