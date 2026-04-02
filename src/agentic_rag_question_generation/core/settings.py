"""Application settings."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from .constants import (
    DEFAULT_API_PREFIX,
    DEFAULT_APP_NAME,
    DEFAULT_APP_VERSION,
    DEFAULT_CELERY_BROKER_URL,
    DEFAULT_CELERY_QUEUE_NAME,
    DEFAULT_CELERY_RESULT_BACKEND,
    DEFAULT_CELERY_TASK_ALWAYS_EAGER,
    DEFAULT_CELERY_TASK_EAGER_PROPAGATES,
    DEFAULT_CONTEXT_MAX_REDUNDANCY_RATIO,
    DEFAULT_CONTEXT_MIN_CHUNK_COUNT,
    DEFAULT_CONTEXT_MIN_TOKEN_COUNT,
    DEFAULT_CONTEXT_NARROWING_BUDGET_RATIO,
    DEFAULT_CONTEXT_TOKEN_BUDGET,
    DEFAULT_DATABASE_URL,
    DEFAULT_DOCUMENT_LANGUAGE,
    DEFAULT_DUPLICATE_SIMILARITY_THRESHOLD,
    DEFAULT_EMBEDDING_MODEL_NAME,
    DEFAULT_EMBEDDING_PROVIDER_HEALTH_URL,
    DEFAULT_EMBEDDING_PROVIDER_URL,
    DEFAULT_EMBEDDING_VECTOR_SIZE,
    DEFAULT_EXPORT_DIRECTORY,
    DEFAULT_GENERATION_MODEL_NAME,
    DEFAULT_GENERATION_PROVIDER_HEALTH_URL,
    DEFAULT_GENERATION_PROVIDER_URL,
    DEFAULT_GENERATION_RETRY_LIMIT,
    DEFAULT_GENERATION_TOKEN_BUDGET,
    DEFAULT_INDEXING_CHUNK_SIZE_CHARACTERS,
    DEFAULT_PROVIDER_HEALTH_TIMEOUT_SECONDS,
    DEFAULT_PROVIDER_TIMEOUT_SECONDS,
    DEFAULT_QDRANT_COLLECTION_NAME,
    DEFAULT_QDRANT_URL,
    DEFAULT_REPAIR_RETRY_LIMIT,
    DEFAULT_RERANKER_MODEL_NAME,
    DEFAULT_RERANKER_PROVIDER_HEALTH_URL,
    DEFAULT_RERANKER_PROVIDER_URL,
    DEFAULT_RETRIEVAL_CANDIDATE_LIMIT,
    DEFAULT_RETRIEVAL_RETRY_LIMIT,
    DEFAULT_VALIDATION_APPROVE_SCORE_THRESHOLD,
    DEFAULT_VALIDATION_GROUNDING_MIN_OVERLAP,
    DEFAULT_VALIDATION_REPAIR_SCORE_THRESHOLD,
    DEFAULT_VALIDATION_RETRY_GENERATION_SCORE_THRESHOLD,
)
from .enums import Environment, ProviderMode


class Settings(BaseSettings):
    """Configuration for API, worker, adapters, and retry policies."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="ARGQ_",
        extra="ignore",
        validate_default=True,
    )

    app_name: str = DEFAULT_APP_NAME
    app_version: str = DEFAULT_APP_VERSION
    environment: Environment = Environment.DEVELOPMENT
    provider_mode: ProviderMode = ProviderMode.MOCK
    api_prefix: str = DEFAULT_API_PREFIX

    database_url: str = DEFAULT_DATABASE_URL
    qdrant_url: str = DEFAULT_QDRANT_URL
    qdrant_collection_name: str = DEFAULT_QDRANT_COLLECTION_NAME

    celery_broker_url: str = DEFAULT_CELERY_BROKER_URL
    celery_result_backend: str = DEFAULT_CELERY_RESULT_BACKEND
    celery_queue_name: str = DEFAULT_CELERY_QUEUE_NAME
    celery_task_always_eager: bool = DEFAULT_CELERY_TASK_ALWAYS_EAGER
    celery_task_eager_propagates: bool = DEFAULT_CELERY_TASK_EAGER_PROPAGATES

    generation_provider_url: str = DEFAULT_GENERATION_PROVIDER_URL
    generation_provider_health_url: str = DEFAULT_GENERATION_PROVIDER_HEALTH_URL
    generation_model_name: str = DEFAULT_GENERATION_MODEL_NAME
    embedding_provider_url: str = DEFAULT_EMBEDDING_PROVIDER_URL
    embedding_provider_health_url: str = DEFAULT_EMBEDDING_PROVIDER_HEALTH_URL
    embedding_model_name: str = DEFAULT_EMBEDDING_MODEL_NAME
    embedding_vector_size: int = Field(default=DEFAULT_EMBEDDING_VECTOR_SIZE, ge=1)
    reranker_provider_url: str = DEFAULT_RERANKER_PROVIDER_URL
    reranker_provider_health_url: str = DEFAULT_RERANKER_PROVIDER_HEALTH_URL
    reranker_model_name: str = DEFAULT_RERANKER_MODEL_NAME

    export_directory: Path = DEFAULT_EXPORT_DIRECTORY
    default_document_language: str = DEFAULT_DOCUMENT_LANGUAGE

    retrieval_retry_limit: int = Field(default=DEFAULT_RETRIEVAL_RETRY_LIMIT, ge=0)
    generation_retry_limit: int = Field(default=DEFAULT_GENERATION_RETRY_LIMIT, ge=0)
    repair_retry_limit: int = Field(default=DEFAULT_REPAIR_RETRY_LIMIT, ge=0)
    retrieval_candidate_limit: int = Field(default=DEFAULT_RETRIEVAL_CANDIDATE_LIMIT, ge=1)
    indexing_chunk_size_characters: int = Field(
        default=DEFAULT_INDEXING_CHUNK_SIZE_CHARACTERS,
        ge=1,
    )
    context_token_budget: int = Field(default=DEFAULT_CONTEXT_TOKEN_BUDGET, ge=1)
    context_min_chunk_count: int = Field(default=DEFAULT_CONTEXT_MIN_CHUNK_COUNT, ge=1)
    context_min_token_count: int = Field(default=DEFAULT_CONTEXT_MIN_TOKEN_COUNT, ge=1)
    context_max_redundancy_ratio: float = Field(
        default=DEFAULT_CONTEXT_MAX_REDUNDANCY_RATIO,
        ge=0.0,
        le=1.0,
    )
    context_narrowing_budget_ratio: float = Field(
        default=DEFAULT_CONTEXT_NARROWING_BUDGET_RATIO,
        gt=0.0,
        le=1.0,
    )
    duplicate_similarity_threshold: float = Field(
        default=DEFAULT_DUPLICATE_SIMILARITY_THRESHOLD,
        ge=0.0,
        le=1.0,
    )
    validation_grounding_min_overlap: int = Field(
        default=DEFAULT_VALIDATION_GROUNDING_MIN_OVERLAP,
        ge=1,
    )
    validation_approve_score_threshold: float = Field(
        default=DEFAULT_VALIDATION_APPROVE_SCORE_THRESHOLD,
        ge=0.0,
        le=1.0,
    )
    validation_repair_score_threshold: float = Field(
        default=DEFAULT_VALIDATION_REPAIR_SCORE_THRESHOLD,
        ge=0.0,
        le=1.0,
    )
    validation_retry_generation_score_threshold: float = Field(
        default=DEFAULT_VALIDATION_RETRY_GENERATION_SCORE_THRESHOLD,
        ge=0.0,
        le=1.0,
    )
    generation_token_budget: int = Field(default=DEFAULT_GENERATION_TOKEN_BUDGET, ge=1)
    provider_timeout_seconds: float = Field(default=DEFAULT_PROVIDER_TIMEOUT_SECONDS, gt=0)
    provider_health_timeout_seconds: float = Field(
        default=DEFAULT_PROVIDER_HEALTH_TIMEOUT_SECONDS,
        gt=0,
    )

    @property
    def resolved_provider_mode(self) -> ProviderMode:
        if "provider_mode" in self.model_fields_set:
            return self.provider_mode
        if self.environment is Environment.PRODUCTION:
            return ProviderMode.REAL
        return ProviderMode.MOCK


@lru_cache
def get_settings() -> Settings:
    return Settings()
