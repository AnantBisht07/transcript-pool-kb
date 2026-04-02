from fastapi.testclient import TestClient

from agentic_rag_question_generation.apps.api import create_app


def test_fastapi_app_starts() -> None:
    app = create_app()

    with TestClient(app) as client:
        response = client.get("/health")
        provider_response = client.get("/health/providers")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "provider_mode": "mock",
        "environment": "development",
    }
    assert provider_response.status_code == 200
    assert provider_response.json()["provider_mode"] == "mock"
