from agentic_rag_question_generation.core.enums import Environment, ProviderMode
from agentic_rag_question_generation.core.settings import Settings


def test_settings_load_from_environment(monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("ARGQ_APP_NAME", "Scaffold Test")
    monkeypatch.setenv("ARGQ_PROVIDER_MODE", "mock")
    monkeypatch.setenv("ARGQ_QDRANT_URL", ":memory:")
    monkeypatch.setenv("ARGQ_GENERATION_PROVIDER_URL", "http://localhost:9100/v1")
    monkeypatch.setenv("ARGQ_GENERATION_PROVIDER_HEALTH_URL", "http://localhost:9100/health")
    monkeypatch.setenv("ARGQ_EMBEDDING_VECTOR_SIZE", "12")
    monkeypatch.setenv("ARGQ_EMBEDDING_PROVIDER_HEALTH_URL", "http://localhost:9200/health")
    monkeypatch.setenv("ARGQ_RERANKER_MODEL_NAME", "bge-reranker-large")
    monkeypatch.setenv("ARGQ_RERANKER_PROVIDER_HEALTH_URL", "http://localhost:9300/health")
    monkeypatch.setenv("ARGQ_EXPORT_DIRECTORY", str(tmp_path / "exports"))
    monkeypatch.setenv("ARGQ_DEFAULT_DOCUMENT_LANGUAGE", "hi")
    monkeypatch.setenv("ARGQ_INDEXING_CHUNK_SIZE_CHARACTERS", "256")
    monkeypatch.setenv("ARGQ_RETRIEVAL_RETRY_LIMIT", "4")
    monkeypatch.setenv("ARGQ_CONTEXT_TOKEN_BUDGET", "8192")
    monkeypatch.setenv("ARGQ_CONTEXT_MIN_CHUNK_COUNT", "3")
    monkeypatch.setenv("ARGQ_CONTEXT_MAX_REDUNDANCY_RATIO", "0.25")
    monkeypatch.setenv("ARGQ_DUPLICATE_SIMILARITY_THRESHOLD", "0.9")
    monkeypatch.setenv("ARGQ_VALIDATION_APPROVE_SCORE_THRESHOLD", "0.88")
    monkeypatch.setenv("ARGQ_CELERY_QUEUE_NAME", "local-queue")
    monkeypatch.setenv("ARGQ_CELERY_TASK_ALWAYS_EAGER", "true")
    monkeypatch.setenv("ARGQ_CELERY_TASK_EAGER_PROPAGATES", "false")
    monkeypatch.setenv("ARGQ_PROVIDER_HEALTH_TIMEOUT_SECONDS", "7")

    settings = Settings()

    assert settings.app_name == "Scaffold Test"
    assert settings.provider_mode is ProviderMode.MOCK
    assert settings.resolved_provider_mode is ProviderMode.MOCK
    assert settings.qdrant_url == ":memory:"
    assert settings.generation_provider_url == "http://localhost:9100/v1"
    assert settings.generation_provider_health_url == "http://localhost:9100/health"
    assert settings.embedding_vector_size == 12
    assert settings.embedding_provider_health_url == "http://localhost:9200/health"
    assert settings.reranker_model_name == "bge-reranker-large"
    assert settings.reranker_provider_health_url == "http://localhost:9300/health"
    assert settings.export_directory == tmp_path / "exports"
    assert settings.default_document_language == "hi"
    assert settings.indexing_chunk_size_characters == 256
    assert settings.retrieval_retry_limit == 4
    assert settings.context_token_budget == 8192
    assert settings.context_min_chunk_count == 3
    assert settings.context_max_redundancy_ratio == 0.25
    assert settings.duplicate_similarity_threshold == 0.9
    assert settings.validation_approve_score_threshold == 0.88
    assert settings.celery_queue_name == "local-queue"
    assert settings.celery_task_always_eager is True
    assert settings.celery_task_eager_propagates is False
    assert settings.provider_health_timeout_seconds == 7


def test_settings_resolve_real_provider_mode_in_production_when_unset() -> None:
    settings = Settings(_env_file=None, environment=Environment.PRODUCTION)

    assert settings.provider_mode is ProviderMode.MOCK
    assert settings.resolved_provider_mode is ProviderMode.REAL


def test_settings_honor_explicit_provider_mode_override_in_production() -> None:
    settings = Settings(
        _env_file=None,
        environment=Environment.PRODUCTION,
        provider_mode=ProviderMode.MOCK,
    )

    assert settings.resolved_provider_mode is ProviderMode.MOCK
