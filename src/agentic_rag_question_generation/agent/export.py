"""Export agent orchestration."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID

from ..core.contracts import GeneratedQuestion, GenerationRequest, ValidationDecision
from ..core.enums import ExportStatus, OutputFormat, QuestionStatus, ValidationAction
from ..core.interfaces import (
    ExportRepositoryProtocol,
    QuestionRepositoryProtocol,
    ValidationRepositoryProtocol,
)
from ..core.settings import Settings, get_settings
from ..generation.tools import ExportTool


@dataclass(slots=True)
class ExportArtifact:
    """Represents a persisted export payload and its location."""

    job_id: UUID
    output_format: OutputFormat
    location: str
    payload: str
    exported_count: int
    status: ExportStatus = ExportStatus.COMPLETED


@dataclass(slots=True)
class ExportAgent:
    """Persists and formats approved questions for downstream delivery."""

    export_tool: ExportTool
    settings: Settings = field(default_factory=get_settings)
    question_repository: QuestionRepositoryProtocol | None = None
    validation_repository: ValidationRepositoryProtocol | None = None
    export_repository: ExportRepositoryProtocol | None = None

    def export(
        self,
        *,
        job_id: UUID,
        request: GenerationRequest,
        questions: Sequence[GeneratedQuestion],
        validation_decisions: Sequence[ValidationDecision],
    ) -> ExportArtifact:
        approved_decisions_by_id = {
            decision.question_id: decision
            for decision in validation_decisions
            if decision.decision is ValidationAction.APPROVE
        }
        approved_questions = [
            question.model_copy(
                update={
                    "quality_score": approved_decisions_by_id[question.question_id].quality_score,
                    "status": QuestionStatus.APPROVED,
                }
            )
            for question in questions
            if question.question_id in approved_decisions_by_id
        ]
        approved_decisions = [
            approved_decisions_by_id[question.question_id] for question in approved_questions
        ]

        if not approved_questions:
            raise ValueError("Export requires at least one approved question.")

        if self.question_repository is not None:
            self.question_repository.add_many(approved_questions, job_id=job_id)
        if self.validation_repository is not None:
            self.validation_repository.add_many(approved_decisions)

        return self.export_approved_questions(
            job_id=job_id,
            output_format=request.output_format,
            questions=approved_questions,
        )

    def export_approved_questions(
        self,
        *,
        job_id: UUID,
        output_format: OutputFormat,
        questions: Sequence[GeneratedQuestion],
    ) -> ExportArtifact:
        if not questions:
            raise ValueError("Export requires at least one approved question.")

        payload = self._build_payload(output_format, questions)
        location = self._write_export(job_id, output_format, payload)

        if self.export_repository is not None:
            self.export_repository.record_export(
                job_id=job_id,
                output_format=output_format,
                location=location,
                status=ExportStatus.COMPLETED,
                question_count=len(questions),
            )

        return ExportArtifact(
            job_id=job_id,
            output_format=output_format,
            location=location,
            payload=payload,
            exported_count=len(questions),
        )

    def _build_payload(
        self,
        output_format: OutputFormat,
        questions: Sequence[GeneratedQuestion],
    ) -> str:
        if output_format is OutputFormat.CSV:
            return self.export_tool.export_csv(questions)
        return self.export_tool.export_json(questions)

    def _write_export(self, job_id: UUID, output_format: OutputFormat, payload: str) -> str:
        export_directory = Path(self.settings.export_directory)
        export_directory.mkdir(parents=True, exist_ok=True)
        export_path = export_directory / f"{job_id}.{output_format.value}"
        export_path.write_text(payload, encoding="utf-8")
        return str(export_path)
