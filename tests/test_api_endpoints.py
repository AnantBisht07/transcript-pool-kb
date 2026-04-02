from __future__ import annotations

from dataclasses import dataclass

from fastapi.testclient import TestClient

from agentic_rag_question_generation.agent.coordinator import CoordinatorAgent
from agentic_rag_question_generation.agent.export import ExportAgent
from agentic_rag_question_generation.agent.generation import GenerationAgent
from agentic_rag_question_generation.agent.validation import ValidationAgent
from agentic_rag_question_generation.apps.api import create_app
from agentic_rag_question_generation.apps.dependencies import ApiServices
from agentic_rag_question_generation.core.contracts import ContextPackage, GenerationRequest
from agentic_rag_question_generation.core.enums import ContextCritiqueDecision
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.db.repositories import (
    ExportRepository,
    JobRepository,
    QuestionRepository,
    ValidationRepository,
)
from agentic_rag_question_generation.generation.service import GenerationService
from agentic_rag_question_generation.generation.tools import ExportTool
from agentic_rag_question_generation.generation.workflow_service import (
    GenerationWorkflowService,
)
from agentic_rag_question_generation.infra.adapters import (
    InMemoryDuplicateDetectionAdapter,
    JsonCsvExportAdapter,
    MockGenerationAdapter,
)
from agentic_rag_question_generation.infra.task_queue import InlineTaskQueue
from agentic_rag_question_generation.retrieval.models import ContextCritiqueResult
from agentic_rag_question_generation.validation.service import ValidationService
from agentic_rag_question_generation.validation.tools import DuplicateDetectionTool


@dataclass(slots=True)
class StubRetrievalAgent:
    context: ContextPackage

    def retrieve(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
        limit: int | None = None,
    ) -> ContextPackage:
        del request, query_override, critique_result, limit
        return self.context


@dataclass(slots=True)
class StubContextCritic:
    def critique(self, context: ContextPackage) -> ContextCritiqueResult:
        del context
        return ContextCritiqueResult(decision=ContextCritiqueDecision.SUFFICIENT)

    def assess(self, context: ContextPackage) -> ContextCritiqueDecision:
        return self.critique(context).decision


def _build_context() -> ContextPackage:
    return ContextPackage(
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        retrieval_query="balanced trees rotations evidence",
        selected_chunk_ids=["chunk-1", "chunk-2"],
        context_text=(
            "[chunk-1] Balanced trees keep lookup time predictable for large datasets.\n\n"
            "[chunk-2] Rotations restore balance after insertions and deletions."
        ),
        token_count=18,
    )


def _request_payload(*, output_format: str = "json") -> dict[str, object]:
    return {
        "course_id": "course-123",
        "module_id": "module-1",
        "lesson_id": "lesson-1",
        "question_count": 1,
        "question_types": ["short_answer"],
        "difficulty": "medium",
        "output_format": output_format,
    }


def _build_test_client(db_session_manager, tmp_path) -> TestClient:
    settings = Settings(
        api_prefix="/api",
        export_directory=tmp_path / "exports",
    )
    job_repository = JobRepository(db_session_manager)
    question_repository = QuestionRepository(db_session_manager)
    validation_repository = ValidationRepository(db_session_manager)
    export_repository = ExportRepository(db_session_manager)
    export_agent = ExportAgent(
        export_tool=ExportTool(formatter=JsonCsvExportAdapter()),
        settings=settings,
        question_repository=question_repository,
        validation_repository=validation_repository,
        export_repository=export_repository,
    )
    workflow_service = GenerationWorkflowService(
        coordinator=CoordinatorAgent(
            retrieval_agent=StubRetrievalAgent(_build_context()),
            context_critic=StubContextCritic(),
            generation_agent=GenerationAgent(
                service=GenerationService(
                    provider=MockGenerationAdapter(),
                    settings=settings,
                )
            ),
            validation_agent=ValidationAgent(
                service=ValidationService(
                    duplicate_detection_tool=DuplicateDetectionTool(
                        provider=InMemoryDuplicateDetectionAdapter(
                            similarity_threshold=settings.duplicate_similarity_threshold
                        )
                    ),
                    settings=settings,
                )
            ),
            export_agent=export_agent,
            settings=settings,
            job_repository=job_repository,
        ),
        job_repository=job_repository,
        question_repository=question_repository,
        export_repository=export_repository,
        export_agent=export_agent,
    )
    app = create_app(
        settings=settings,
        services=ApiServices(workflow_service=workflow_service),
        task_queue=InlineTaskQueue(workflow_service=workflow_service),
    )
    return TestClient(app)


def _submit_job(client: TestClient, *, output_format: str = "json") -> str:
    response = client.post(
        "/api/generation/jobs",
        json=_request_payload(output_format=output_format),
    )
    assert response.status_code == 202
    return response.json()["job_id"]


def test_generation_request_endpoint_validates_payload() -> None:
    app = create_app()

    with TestClient(app) as client:
        response = client.post(
            "/api/generation/jobs",
            json={
                "course_id": "",
                "question_count": 0,
                "question_types": [],
                "difficulty": "medium",
            },
        )

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "request_validation_error"
    assert body["error"]["details"]


def test_job_submission_flow_returns_job_handle_and_completes_workflow(
    db_session_manager,
    tmp_path,
) -> None:
    with _build_test_client(db_session_manager, tmp_path) as client:
        response = client.post("/api/generation/jobs", json=_request_payload())

        assert response.status_code == 202
        body = response.json()
        assert body["status"] == "pending"
        assert body["job_id"]
        assert body["request_id"]

        status_response = client.get(f"/api/generation/jobs/{body['job_id']}")

    assert status_response.status_code == 200
    assert status_response.json()["status"] == "completed"


def test_job_status_endpoint_returns_export_metadata(
    db_session_manager,
    tmp_path,
) -> None:
    with _build_test_client(db_session_manager, tmp_path) as client:
        job_id = _submit_job(client)
        response = client.get(f"/api/generation/jobs/{job_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["approved_question_count"] == 1
    assert len(body["exports"]) == 1
    assert body["exports"][0]["output_format"] == "json"
    assert body["exports"][0]["status"] == "completed"
    assert body["exports"][0]["question_count"] == 1


def test_fetch_approved_questions_endpoint_returns_structured_questions(
    db_session_manager,
    tmp_path,
) -> None:
    with _build_test_client(db_session_manager, tmp_path) as client:
        job_id = _submit_job(client)
        response = client.get(f"/api/generation/jobs/{job_id}/questions")

    assert response.status_code == 200
    body = response.json()
    assert body["job_id"] == job_id
    assert body["count"] == 1
    assert body["questions"][0]["status"] == "approved"
    assert body["questions"][0]["source_chunk_ids"] == ["chunk-1"]


def test_export_json_endpoint_returns_json_payload(
    db_session_manager,
    tmp_path,
) -> None:
    with _build_test_client(db_session_manager, tmp_path) as client:
        job_id = _submit_job(client)
        response = client.get(f"/api/generation/jobs/{job_id}/export/json")
        status_response = client.get(f"/api/generation/jobs/{job_id}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["status"] == "approved"
    assert len(status_response.json()["exports"]) == 1


def test_export_csv_endpoint_returns_csv_payload_and_persists_metadata(
    db_session_manager,
    tmp_path,
) -> None:
    with _build_test_client(db_session_manager, tmp_path) as client:
        job_id = _submit_job(client)
        response = client.get(f"/api/generation/jobs/{job_id}/export/csv")
        status_response = client.get(f"/api/generation/jobs/{job_id}")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert "question_id,question_type,question,answer,difficulty,status" in response.text
    export_formats = [item["output_format"] for item in status_response.json()["exports"]]
    assert export_formats == ["json", "csv"]
