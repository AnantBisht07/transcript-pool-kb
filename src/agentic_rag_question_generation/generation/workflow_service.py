"""Workflow service for job submission, execution, and export retrieval."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID, uuid4

from ..agent.coordinator import CoordinationResult, CoordinatorAgent
from ..agent.export import ExportAgent, ExportArtifact
from ..core.contracts import GeneratedQuestion, GenerationRequest, JobStatus, utc_now
from ..core.enums import JobState, OutputFormat
from ..core.interfaces import (
    ExportRepositoryProtocol,
    JobRepositoryProtocol,
    QuestionRepositoryProtocol,
)

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class GenerationWorkflowService:
    """Coordinates job submission, execution, and export access."""

    coordinator: CoordinatorAgent
    job_repository: JobRepositoryProtocol
    question_repository: QuestionRepositoryProtocol
    export_repository: ExportRepositoryProtocol
    export_agent: ExportAgent

    def submit_job(self, request: GenerationRequest) -> JobStatus:
        del request
        job = JobStatus(request_id=uuid4(), status=JobState.PENDING)
        return self.job_repository.create_job(job)

    def run_job(
        self,
        *,
        job_id: UUID,
        request: GenerationRequest,
    ) -> CoordinationResult | None:
        job = self.get_job(job_id)
        if job is None:
            raise KeyError(f"Job '{job_id}' does not exist.")

        try:
            return self.coordinator.coordinate_for_job(request, job)
        except Exception:
            failed_job = job.model_copy(
                update={
                    "status": JobState.FAILED,
                    "error_message": "Workflow execution failed unexpectedly.",
                    "updated_at": utc_now(),
                }
            )
            self.job_repository.update_job(failed_job)
            logger.exception(
                "workflow_execution_failed",
                extra={
                    "job_id": str(job_id),
                    "request_id": str(job.request_id),
                },
            )
            return None

    def get_job(self, job_id: UUID) -> JobStatus | None:
        return self.job_repository.get_job(job_id)

    def list_questions(self, job_id: UUID) -> list[GeneratedQuestion]:
        return self.question_repository.list_by_job_id(job_id)

    def list_exports(self, job_id: UUID) -> list[dict[str, object]]:
        return self.export_repository.list_by_job_id(job_id)

    def export_job(
        self,
        *,
        job_id: UUID,
        output_format: OutputFormat,
    ) -> ExportArtifact:
        job = self.get_job(job_id)
        if job is None:
            raise KeyError(f"Job '{job_id}' does not exist.")
        if job.status is not JobState.COMPLETED:
            raise RuntimeError("Job outputs are not ready for export.")

        questions = self.list_questions(job_id)
        if not questions:
            raise ValueError("No approved questions are available for export.")

        existing_export = self._load_existing_export(
            job_id=job_id,
            output_format=output_format,
            exported_count=len(questions),
        )
        if existing_export is not None:
            return existing_export

        return self.export_agent.export_approved_questions(
            job_id=job_id,
            output_format=output_format,
            questions=questions,
        )

    def _load_existing_export(
        self,
        *,
        job_id: UUID,
        output_format: OutputFormat,
        exported_count: int,
    ) -> ExportArtifact | None:
        for export_record in reversed(self.export_repository.list_by_job_id(job_id)):
            if export_record["output_format"] is not output_format:
                continue

            location = Path(str(export_record["location"]))
            if not location.exists():
                continue

            return ExportArtifact(
                job_id=job_id,
                output_format=output_format,
                location=str(location),
                payload=location.read_text(encoding="utf-8"),
                exported_count=exported_count,
                status=export_record["status"],
            )
        return None
