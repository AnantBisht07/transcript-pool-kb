from __future__ import annotations

from pathlib import Path


def test_production_deployment_assets_are_aligned() -> None:
    env_defaults = _parse_env_file(Path(".env.production.example"))
    compose_text = Path("docker-compose.production.yml").read_text(encoding="utf-8")
    docs_text = Path("docs/production_deployment.md").read_text(encoding="utf-8")

    assert env_defaults["ARGQ_ENVIRONMENT"] == "production"
    assert "ARGQ_GENERATION_PROVIDER_URL" in env_defaults
    assert "ARGQ_GENERATION_PROVIDER_HEALTH_URL" in env_defaults
    assert "ARGQ_EMBEDDING_PROVIDER_URL" in env_defaults
    assert "ARGQ_EMBEDDING_PROVIDER_HEALTH_URL" in env_defaults
    assert "ARGQ_RERANKER_PROVIDER_URL" in env_defaults
    assert "ARGQ_RERANKER_PROVIDER_HEALTH_URL" in env_defaults
    assert "ARGQ_ENVIRONMENT: ${ARGQ_ENVIRONMENT:-production}" in compose_text
    assert "ARGQ_GENERATION_PROVIDER_HEALTH_URL" in compose_text
    assert "ARGQ_EMBEDDING_PROVIDER_HEALTH_URL" in compose_text
    assert "ARGQ_RERANKER_PROVIDER_HEALTH_URL" in compose_text
    assert "GET /health/providers" in docs_text
    assert "Lambda Cloud" in docs_text
    assert "docker-compose.production.yml" in docs_text


def _parse_env_file(path: Path) -> dict[str, str]:
    env_values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, value = stripped.split("=", maxsplit=1)
        env_values[key] = value
    return env_values
