"""Task-queue adapters used by the API layer."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from celery import Celery

from ..agent.ingestion import IngestionAgent
from ..apps.tasks import (
    GENERATION_WORKFLOW_TASK_NAME,
    INDEXING_WORKFLOW_TASK_NAME,
)
from ..core.contracts import GenerationRequest
from ..generation.workflow_service import GenerationWorkflowService
from ..ingestion.models import IndexingRequest


@dataclass(slots=True)
class CeleryTaskQueue:
    """Dispatches workflow jobs to Celery tasks."""

    worker_app: Celery

    def enqueue_generation_job(
        self,
        *,
        job_id: UUID,
        request: GenerationRequest,
    ) -> str:
        task = self.worker_app.tasks[GENERATION_WORKFLOW_TASK_NAME]
        result = task.apply_async(
            kwargs={
                "job_id": str(job_id),
                "request_payload": request.model_dump(mode="json"),
            }
        )
        return result.id

    def enqueue_indexing_job(self, request: IndexingRequest) -> str:
        task = self.worker_app.tasks[INDEXING_WORKFLOW_TASK_NAME]
        result = task.apply_async(
            kwargs={
                "request_payload": {
                    "source_path": str(request.source_path),
                    "course_id": request.course_id,
                    "module_id": request.module_id,
                    "lesson_id": request.lesson_id,
                    "document_id": request.document_id,
                    "language": request.language,
                    "source_uri": request.source_uri,
                    "metadata": dict(request.metadata),
                }
            }
        )
        return result.id


@dataclass(slots=True)
class InlineTaskQueue:
    """Runs workflow jobs inline for tests and local smoke execution."""

    workflow_service: GenerationWorkflowService
    ingestion_agent: IngestionAgent | None = None

    def enqueue_generation_job(
        self,
        *,
        job_id: UUID,
        request: GenerationRequest,
    ) -> str:
        self.workflow_service.run_job(job_id=job_id, request=request)
        return str(job_id)

    def enqueue_indexing_job(self, request: IndexingRequest) -> str:
        if self.ingestion_agent is None:
            raise RuntimeError("Inline indexing requires an ingestion agent.")
        result = self.ingestion_agent.index(request)
        return result.document_id
