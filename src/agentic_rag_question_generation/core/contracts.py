"""Shared schemas used across agents, tools, and services."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .enums import (
    DifficultyLevel,
    Environment,
    HealthStatus,
    JobState,
    OutputFormat,
    ProviderKind,
    ProviderMode,
    QuestionStatus,
    QuestionType,
    SourceContentType,
    ValidationAction,
)


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(UTC)


class CoreModel(BaseModel):
    """Base model for internal contracts."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


class GenerationRequest(CoreModel):
    course_id: str = Field(min_length=1)
    module_id: str | None = Field(default=None, min_length=1)
    lesson_id: str | None = Field(default=None, min_length=1)
    question_count: int = Field(default=1, ge=1)
    question_types: list[QuestionType] = Field(
        default_factory=lambda: [QuestionType.MCQ],
        min_length=1,
    )
    difficulty: DifficultyLevel = DifficultyLevel.MEDIUM
    output_format: OutputFormat = OutputFormat.JSON


class TranscriptChunk(CoreModel):
    chunk_id: str = Field(min_length=1)
    document_id: str = Field(min_length=1)
    course_id: str = Field(min_length=1)
    module_id: str | None = Field(default=None, min_length=1)
    lesson_id: str | None = Field(default=None, min_length=1)
    source_type: SourceContentType = SourceContentType.TXT
    text: str = Field(min_length=1)
    position: int = Field(default=0, ge=0)
    language: str | None = Field(default=None, min_length=2, max_length=16)
    speaker: str | None = Field(default=None, min_length=1)
    start_timestamp: float | None = Field(default=None, ge=0)
    end_timestamp: float | None = Field(default=None, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_timestamps(self) -> TranscriptChunk:
        if (
            self.start_timestamp is not None
            and self.end_timestamp is not None
            and self.end_timestamp < self.start_timestamp
        ):
            raise ValueError("end_timestamp must be greater than or equal to start_timestamp.")
        return self


class ContextPackage(CoreModel):
    request_id: UUID = Field(default_factory=uuid4)
    course_id: str = Field(min_length=1)
    module_id: str | None = Field(default=None, min_length=1)
    lesson_id: str | None = Field(default=None, min_length=1)
    retrieval_query: str = ""
    selected_chunk_ids: list[str] = Field(default_factory=list)
    context_text: str = ""
    token_count: int = Field(default=0, ge=0)
    coverage_notes: list[str] = Field(default_factory=list)


class GeneratedQuestion(CoreModel):
    question_id: UUID = Field(default_factory=uuid4)
    question_type: QuestionType
    question: str = Field(min_length=1)
    options: list[str] = Field(default_factory=list)
    answer: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    difficulty: DifficultyLevel
    source_chunk_ids: list[str] = Field(min_length=1)
    course_id: str = Field(min_length=1)
    module_id: str | None = Field(default=None, min_length=1)
    lesson_id: str | None = Field(default=None, min_length=1)
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)
    status: QuestionStatus = QuestionStatus.DRAFT
    created_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_question_shape(self) -> GeneratedQuestion:
        if self.question_type == QuestionType.MCQ and len(self.options) < 2:
            raise ValueError("MCQ questions must include at least two options.")
        if self.question_type == QuestionType.SHORT_ANSWER and self.options:
            raise ValueError("Short-answer questions must not include options.")
        return self


class ValidationDecision(CoreModel):
    question_id: UUID
    grounded: bool = False
    duplicate: bool = False
    difficulty_match: bool = False
    quality_score: float = Field(default=0.0, ge=0.0, le=1.0)
    decision: ValidationAction = ValidationAction.RETRY_GENERATION
    notes: list[str] = Field(default_factory=list)
    validated_at: datetime = Field(default_factory=utc_now)


class ProviderHealthStatus(CoreModel):
    provider: ProviderKind
    mode: ProviderMode
    status: HealthStatus
    healthy: bool
    endpoint: str | None = None
    model_name: str | None = None
    detail: str = Field(min_length=1)


class ProviderHealthReport(CoreModel):
    status: HealthStatus = HealthStatus.OK
    provider_mode: ProviderMode
    environment: Environment
    providers: list[ProviderHealthStatus] = Field(default_factory=list)
    checked_at: datetime = Field(default_factory=utc_now)


class JobStatus(CoreModel):
    job_id: UUID = Field(default_factory=uuid4)
    request_id: UUID = Field(default_factory=uuid4)
    status: JobState = JobState.PENDING
    retrieval_attempts: int = Field(default=0, ge=0)
    generation_attempts: int = Field(default=0, ge=0)
    repair_attempts: int = Field(default=0, ge=0)
    error_message: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    @model_validator(mode="after")
    def validate_timestamps(self) -> JobStatus:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must be greater than or equal to created_at.")
        return self
