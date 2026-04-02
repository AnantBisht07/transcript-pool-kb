from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from uuid import UUID, uuid4

from agentic_rag_question_generation.apps import tasks as worker_tasks
from agentic_rag_question_generation.apps.tasks import (
    GENERATION_WORKFLOW_TASK_NAME,
    INDEXING_WORKFLOW_TASK_NAME,
)
from agentic_rag_question_generation.apps.worker import create_worker_app
from agentic_rag_question_generation.core.contracts import GenerationRequest, JobStatus
from agentic_rag_question_generation.core.enums import JobState
from agentic_rag_question_generation.core.settings import Settings


@dataclass(slots=True)
class FakeWorkflowService:
    calls: list[tuple[UUID, GenerationRequest]]

    def run_job(self, *, job_id: UUID, request: GenerationRequest):
        self.calls.append((job_id, request))
        return SimpleNamespace(approved_questions=[object(), object()])

    @staticmethod
    def get_job(job_id: UUID) -> JobStatus:
        return JobStatus(job_id=job_id, status=JobState.COMPLETED)


@dataclass(slots=True)
class FakeIngestionAgent:
    calls: list[object]

    def index(self, request):
        self.calls.append(request)
        return SimpleNamespace(
            document_id=request.document_id or "doc-1",
            chunks=[object(), object(), object()],
            raw_segment_count=3,
            normalized_segment_count=3,
        )


@dataclass(slots=True)
class FakeServices:
    workflow_service: FakeWorkflowService | None = None
    ingestion_agent: FakeIngestionAgent | None = None

    def dispose(self) -> None:
        return None


def test_worker_app_registers_workflow_tasks() -> None:
    worker = create_worker_app(
        Settings(
            celery_broker_url="memory://",
            celery_result_backend="cache+memory://",
            celery_task_always_eager=True,
        )
    )

    assert GENERATION_WORKFLOW_TASK_NAME in worker.tasks
    assert INDEXING_WORKFLOW_TASK_NAME in worker.tasks


def test_generation_task_wiring_invokes_workflow_service(monkeypatch) -> None:
    workflow_service = FakeWorkflowService(calls=[])
    monkeypatch.setattr(
        worker_tasks,
        "build_api_services",
        lambda settings=None: FakeServices(workflow_service=workflow_service),
    )

    worker = create_worker_app(
        Settings(
            celery_broker_url="memory://",
            celery_result_backend="cache+memory://",
            celery_task_always_eager=True,
        )
    )
    job_id = uuid4()

    result = worker.tasks[GENERATION_WORKFLOW_TASK_NAME].apply_async(
        kwargs={
            "job_id": str(job_id),
            "request_payload": {
                "course_id": "course-123",
                "module_id": "module-1",
                "lesson_id": "lesson-1",
                "question_count": 2,
                "question_types": ["short_answer"],
                "difficulty": "medium",
                "output_format": "json",
            },
        }
    ).get()

    assert len(workflow_service.calls) == 1
    called_job_id, request = workflow_service.calls[0]
    assert called_job_id == job_id
    assert request.course_id == "course-123"
    assert result == {
        "job_id": str(job_id),
        "status": "completed",
        "approved_question_count": 2,
    }


def test_indexing_task_wiring_invokes_ingestion_agent(monkeypatch, tmp_path) -> None:
    ingestion_agent = FakeIngestionAgent(calls=[])
    source_path = tmp_path / "lesson.txt"
    source_path.write_text("Balanced trees keep lookups efficient.", encoding="utf-8")
    monkeypatch.setattr(
        worker_tasks,
        "build_api_services",
        lambda settings=None: FakeServices(ingestion_agent=ingestion_agent),
    )

    worker = create_worker_app(
        Settings(
            celery_broker_url="memory://",
            celery_result_backend="cache+memory://",
            celery_task_always_eager=True,
        )
    )

    result = worker.tasks[INDEXING_WORKFLOW_TASK_NAME].apply_async(
        kwargs={
            "request_payload": {
                "source_path": str(source_path),
                "course_id": "course-123",
                "module_id": "module-1",
                "lesson_id": "lesson-1",
                "document_id": "doc-1",
                "metadata": {"title": "Lesson 1"},
            }
        }
    ).get()

    assert len(ingestion_agent.calls) == 1
    request = ingestion_agent.calls[0]
    assert request.course_id == "course-123"
    assert request.source_path == source_path
    assert result == {
        "document_id": "doc-1",
        "chunk_count": 3,
        "raw_segment_count": 3,
        "normalized_segment_count": 3,
    }


def test_worker_app_loads_startup_config() -> None:
    worker = create_worker_app(
        Settings(
            celery_broker_url="redis://redis:6379/5",
            celery_result_backend="redis://redis:6379/6",
            celery_queue_name="runtime-jobs",
            celery_task_always_eager=True,
            celery_task_eager_propagates=False,
        )
    )

    assert worker.conf.broker_url == "redis://redis:6379/5"
    assert worker.conf.result_backend == "redis://redis:6379/6"
    assert worker.conf.task_default_queue == "runtime-jobs"
    assert worker.conf.task_always_eager is True
    assert worker.conf.task_eager_propagates is False
