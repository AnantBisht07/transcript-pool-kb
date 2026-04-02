from __future__ import annotations

from dataclasses import dataclass
from urllib.error import URLError

from fastapi.testclient import TestClient

from agentic_rag_question_generation.apps.api import create_app
from agentic_rag_question_generation.core.contracts import (
    ProviderHealthReport,
    ProviderHealthStatus,
)
from agentic_rag_question_generation.core.enums import (
    Environment,
    HealthStatus,
    ProviderKind,
    ProviderMode,
)
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.infra.health import HttpProviderHealthChecker


class _ResponseStub:
    def __init__(self, status: int) -> None:
        self.status = status

    def __enter__(self) -> _ResponseStub:
        return self

    def __exit__(self, exc_type, exc, exc_tb) -> None:
        del exc_type, exc, exc_tb


def test_http_provider_health_checker_skips_external_probes_in_mock_mode() -> None:
    calls: list[object] = []

    def opener(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("mock mode should not open provider URLs")

    checker = HttpProviderHealthChecker(
        settings=Settings(_env_file=None, provider_mode=ProviderMode.MOCK),
        opener=opener,
    )

    report = checker.check_all()

    assert report.status is HealthStatus.OK
    assert report.provider_mode is ProviderMode.MOCK
    assert all(provider.status is HealthStatus.SKIPPED for provider in report.providers)
    assert calls == []


def test_http_provider_health_checker_reports_reachable_real_providers() -> None:
    def opener(request, timeout):
        del timeout
        assert request.full_url.endswith("/health")
        return _ResponseStub(status=200)

    checker = HttpProviderHealthChecker(
        settings=Settings(_env_file=None, environment=Environment.PRODUCTION),
        opener=opener,
    )

    report = checker.check_all()

    assert report.status is HealthStatus.OK
    assert report.provider_mode is ProviderMode.REAL
    assert all(provider.healthy for provider in report.providers)


def test_http_provider_health_checker_reports_degraded_real_providers() -> None:
    def opener(request, timeout):
        del request, timeout
        raise URLError("connection refused")

    checker = HttpProviderHealthChecker(
        settings=Settings(_env_file=None, environment=Environment.PRODUCTION),
        opener=opener,
    )

    report = checker.check_all()

    assert report.status is HealthStatus.DEGRADED
    assert any(not provider.healthy for provider in report.providers)


@dataclass(slots=True)
class _StubProviderHealthChecker:
    report: ProviderHealthReport

    def check_all(self) -> ProviderHealthReport:
        return self.report


def test_provider_health_endpoint_returns_503_for_degraded_production_providers() -> None:
    report = ProviderHealthReport(
        status=HealthStatus.DEGRADED,
        provider_mode=ProviderMode.REAL,
        environment=Environment.PRODUCTION,
        providers=[
            ProviderHealthStatus(
                provider=ProviderKind.GENERATION,
                mode=ProviderMode.REAL,
                status=HealthStatus.DEGRADED,
                healthy=False,
                endpoint="https://generation.internal.example/health",
                model_name="qwen-instruct",
                detail="Provider endpoint was unreachable: connection refused.",
            )
        ],
    )
    app = create_app(
        settings=Settings(_env_file=None, environment=Environment.PRODUCTION),
        provider_health_checker=_StubProviderHealthChecker(report=report),
    )

    with TestClient(app) as client:
        response = client.get("/health/providers")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["providers"][0]["provider"] == "generation"
    assert body["providers"][0]["healthy"] is False


def test_provider_health_endpoint_reports_mock_mode_as_healthy() -> None:
    app = create_app(settings=Settings(_env_file=None, provider_mode=ProviderMode.MOCK))

    with TestClient(app) as client:
        response = client.get("/health/providers")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["provider_mode"] == "mock"
    assert {item["status"] for item in body["providers"]} == {"skipped"}
