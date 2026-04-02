"""Celery task definitions for local and production workflow execution."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from uuid import UUID

from celery import Celery

from ..core.contracts import GenerationRequest
from ..core.settings import get_settings
from ..ingestion.models import IndexingRequest
from .dependencies import build_api_services

GENERATION_WORKFLOW_TASK_NAME = (
    "agentic_rag_question_generation.workflows.run_generation_workflow"
)
INDEXING_WORKFLOW_TASK_NAME = (
    "agentic_rag_question_generation.workflows.run_indexing_workflow"
)


def register_worker_tasks(worker: Celery) -> None:
    """Register workflow tasks on a worker app exactly once."""

    if GENERATION_WORKFLOW_TASK_NAME not in worker.tasks:
        worker.task(name=GENERATION_WORKFLOW_TASK_NAME)(_run_generation_workflow)
    if INDEXING_WORKFLOW_TASK_NAME not in worker.tasks:
        worker.task(name=INDEXING_WORKFLOW_TASK_NAME)(_run_indexing_workflow)


def _run_generation_workflow(
    *,
    job_id: str,
    request_payload: dict[str, Any],
) -> dict[str, Any]:
    settings = get_settings()
    services = build_api_services(settings)
    try:
        result = services.workflow_service.run_job(
            job_id=UUID(job_id),
            request=GenerationRequest.model_validate(request_payload),
        )
        final_job = services.workflow_service.get_job(UUID(job_id))
        return {
            "job_id": job_id,
            "status": final_job.status.value if final_job is not None else "missing",
            "approved_question_count": (
                len(result.approved_questions) if result is not None else 0
            ),
        }
    finally:
        services.dispose()


def _run_indexing_workflow(*, request_payload: dict[str, Any]) -> dict[str, Any]:
    settings = get_settings()
    services = build_api_services(settings)
    if services.ingestion_agent is None:
        services.dispose()
        raise RuntimeError("Ingestion agent runtime dependencies are unavailable.")

    try:
        indexing_request = _build_indexing_request(request_payload)
        result = services.ingestion_agent.index(indexing_request)
        return {
            "document_id": result.document_id,
            "chunk_count": len(result.chunks),
            "raw_segment_count": result.raw_segment_count,
            "normalized_segment_count": result.normalized_segment_count,
        }
    finally:
        services.dispose()


def _build_indexing_request(payload: dict[str, Any]) -> IndexingRequest:
    source_path = payload.get("source_path")
    if not isinstance(source_path, str) or not source_path:
        raise ValueError("Indexing task payload must include a non-empty source_path.")

    course_id = payload.get("course_id")
    if not isinstance(course_id, str) or not course_id:
        raise ValueError("Indexing task payload must include a non-empty course_id.")

    return IndexingRequest(
        source_path=Path(source_path),
        course_id=course_id,
        module_id=_coerce_optional_string(payload.get("module_id")),
        lesson_id=_coerce_optional_string(payload.get("lesson_id")),
        document_id=_coerce_optional_string(payload.get("document_id")),
        language=_coerce_optional_string(payload.get("language")),
        source_uri=_coerce_optional_string(payload.get("source_uri")),
        metadata=_coerce_metadata(payload.get("metadata")),
    )


def _coerce_optional_string(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


def _coerce_metadata(value: object) -> dict[str, Any]:
    return dict(value) if isinstance(value, dict) else {}
