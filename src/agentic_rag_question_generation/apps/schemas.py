"""Transport schemas for the FastAPI layer."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ..core.contracts import GeneratedQuestion, GenerationRequest, JobStatus
from ..core.enums import (
    DifficultyLevel,
    Environment,
    ExportStatus,
    HealthStatus,
    JobState,
    OutputFormat,
    ProviderKind,
    ProviderMode,
    QuestionStatus,
    QuestionType,
)


class ApiModel(BaseModel):
    """Base transport model for API requests and responses."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class GenerationRequestPayload(ApiModel):
    """External payload for submitting a generation workflow."""

    course_id: str = Field(min_length=1)
    module_id: str | None = Field(default=None, min_length=1)
    lesson_id: str | None = Field(default=None, min_length=1)
    question_count: int = Field(ge=1)
    question_types: list[QuestionType] = Field(min_length=1)
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    output_format: OutputFormat = OutputFormat.JSON

    def to_domain(self) -> GenerationRequest:
        return GenerationRequest.model_validate(self.model_dump(mode="python"))


class JobSubmissionResponse(ApiModel):
    job_id: UUID
    request_id: UUID
    status: JobState

    @classmethod
    def from_job(cls, job: JobStatus) -> JobSubmissionResponse:
        return cls(
            job_id=job.job_id,
            request_id=job.request_id,
            status=job.status,
        )


class HealthResponse(ApiModel):
    status: HealthStatus
    provider_mode: ProviderMode
    environment: Environment


class ProviderHealthStatusResponse(ApiModel):
    provider: ProviderKind
    mode: ProviderMode
    status: HealthStatus
    healthy: bool
    endpoint: str | None = None
    model_name: str | None = None
    detail: str


class ProviderHealthResponse(ApiModel):
    status: HealthStatus
    provider_mode: ProviderMode
    environment: Environment
    providers: list[ProviderHealthStatusResponse]
    checked_at: datetime


class ExportMetadataResponse(ApiModel):
    export_id: str
    job_id: str
    output_format: OutputFormat
    location: str
    status: ExportStatus
    question_count: int
    created_at: datetime


class JobStatusResponse(ApiModel):
    job_id: UUID
    request_id: UUID
    status: JobState
    retrieval_attempts: int
    generation_attempts: int
    repair_attempts: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    approved_question_count: int = 0
    exports: list[ExportMetadataResponse] = Field(default_factory=list)

    @classmethod
    def from_domain(
        cls,
        job: JobStatus,
        *,
        approved_question_count: int,
        exports: list[dict[str, Any]],
    ) -> JobStatusResponse:
        return cls(
            job_id=job.job_id,
            request_id=job.request_id,
            status=job.status,
            retrieval_attempts=job.retrieval_attempts,
            generation_attempts=job.generation_attempts,
            repair_attempts=job.repair_attempts,
            error_message=job.error_message,
            created_at=job.created_at,
            updated_at=job.updated_at,
            approved_question_count=approved_question_count,
            exports=[
                ExportMetadataResponse.model_validate(export_record)
                for export_record in exports
            ],
        )


class ApprovedQuestionResponse(ApiModel):
    question_id: UUID
    question_type: QuestionType
    question: str
    options: list[str] = Field(default_factory=list)
    answer: str
    explanation: str
    difficulty: DifficultyLevel
    source_chunk_ids: list[str]
    course_id: str
    module_id: str | None = None
    lesson_id: str | None = None
    quality_score: float
    status: QuestionStatus
    created_at: datetime

    @classmethod
    def from_domain(cls, question: GeneratedQuestion) -> ApprovedQuestionResponse:
        return cls.model_validate(question.model_dump(mode="python"))


class ApprovedQuestionsResponse(ApiModel):
    job_id: UUID
    count: int
    questions: list[ApprovedQuestionResponse]

    @classmethod
    def from_domain(
        cls,
        *,
        job_id: UUID,
        questions: list[GeneratedQuestion],
    ) -> ApprovedQuestionsResponse:
        return cls(
            job_id=job_id,
            count=len(questions),
            questions=[ApprovedQuestionResponse.from_domain(question) for question in questions],
        )


class ErrorDetail(ApiModel):
    code: str
    message: str
    details: list[dict[str, Any]] = Field(default_factory=list)


class ErrorResponse(ApiModel):
    error: ErrorDetail
