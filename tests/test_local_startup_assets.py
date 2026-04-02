from __future__ import annotations

from pathlib import Path


def test_docker_compose_uses_built_in_fallbacks_for_app_services() -> None:
    compose_text = Path("docker-compose.yml").read_text(encoding="utf-8")

    assert "env_file:" not in compose_text
    assert "environment: *app-environment" in compose_text
    assert "${ARGQ_PROVIDER_MODE:-mock}" in compose_text
    assert '${API_HOST_PORT:-8000}:8000' in compose_text
    assert '${POSTGRES_HOST_PORT:-5432}:5432' in compose_text
    assert '${QDRANT_HTTP_HOST_PORT:-6333}:6333' in compose_text
    assert '${REDIS_HOST_PORT:-6379}:6379' in compose_text
    assert (
        "${ARGQ_DATABASE_URL:-postgresql+psycopg://postgres:postgres@postgres:5432/agentic_rag}"
        in compose_text
    )
    assert "${ARGQ_QDRANT_URL:-http://qdrant:6333}" in compose_text
    assert "${ARGQ_CELERY_BROKER_URL:-redis://redis:6379/0}" in compose_text


def test_sample_env_and_local_docs_match_fresh_clone_startup_contract() -> None:
    env_defaults = _parse_env_file(Path(".env.example"))
    docs_text = Path("docs/local_development.md").read_text(encoding="utf-8")
    dockerfile_text = Path("Dockerfile").read_text(encoding="utf-8")
    sample_data_path = Path("sample_data/lesson.txt")
    ci_workflow_text = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert env_defaults["API_HOST_PORT"] == "8000"
    assert env_defaults["POSTGRES_HOST_PORT"] == "5432"
    assert env_defaults["QDRANT_HTTP_HOST_PORT"] == "6333"
    assert env_defaults["REDIS_HOST_PORT"] == "6379"
    assert env_defaults["ARGQ_PROVIDER_MODE"] == "mock"
    assert env_defaults["ARGQ_DATABASE_URL"] == (
        "postgresql+psycopg://postgres:postgres@postgres:5432/agentic_rag"
    )
    assert env_defaults["ARGQ_QDRANT_URL"] == "http://qdrant:6333"
    assert env_defaults["ARGQ_CELERY_BROKER_URL"] == "redis://redis:6379/0"
    assert env_defaults["ARGQ_CELERY_RESULT_BACKEND"] == "redis://redis:6379/1"
    assert "docker compose up --build" in docs_text
    assert "API_HOST_PORT" in docs_text
    assert "POSTGRES_HOST_PORT" in docs_text
    assert "QDRANT_HTTP_HOST_PORT" in docs_text
    assert "REDIS_HOST_PORT" in docs_text
    assert "docker compose config" in docs_text
    assert "You can start the stack without creating a `.env` file." in docs_text
    assert "Copy-Item .env.example .env" in docs_text
    assert "/app/sample_data/lesson.txt" in docs_text
    assert "COPY sample_data ./sample_data" in dockerfile_text
    assert sample_data_path.exists()
    assert "docker compose config" in ci_workflow_text
    assert "python -m pytest" in ci_workflow_text


def _parse_env_file(path: Path) -> dict[str, str]:
    env_values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, value = stripped.split("=", maxsplit=1)
        env_values[key] = value
    return env_values
