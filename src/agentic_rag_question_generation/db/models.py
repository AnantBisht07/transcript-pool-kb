"""SQLAlchemy ORM models for persistence."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Float, ForeignKey, Index, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from ..core.contracts import utc_now


class Base(DeclarativeBase):
    """Base SQLAlchemy model class."""


class TimestampMixin:
    """Shared timestamp columns for mutable persistence records."""

    created_at: Mapped[datetime] = mapped_column(default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(default=utc_now, onupdate=utc_now)


class DocumentRecord(TimestampMixin, Base):
    """Source document metadata persisted for indexing."""

    __tablename__ = "documents"

    document_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    course_id: Mapped[str] = mapped_column(String(255), index=True)
    module_id: Mapped[str | None] = mapped_column(String(255), index=True)
    lesson_id: Mapped[str | None] = mapped_column(String(255), index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_uri: Mapped[str | None] = mapped_column(String(1024))
    document_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)

    chunks: Mapped[list[TranscriptChunkRecord]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
    )


class TranscriptChunkRecord(TimestampMixin, Base):
    """Transcript chunk metadata and text persisted in Postgres."""

    __tablename__ = "transcript_chunks"
    __table_args__ = (
        Index("ix_transcript_chunks_scope", "course_id", "module_id", "lesson_id"),
        Index("ix_transcript_chunks_document_position", "document_id", "position"),
    )

    chunk_id: Mapped[str] = mapped_column(String(255), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        ForeignKey("documents.document_id", ondelete="CASCADE")
    )
    course_id: Mapped[str] = mapped_column(String(255), index=True)
    module_id: Mapped[str | None] = mapped_column(String(255), index=True)
    lesson_id: Mapped[str | None] = mapped_column(String(255), index=True)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    position: Mapped[int] = mapped_column(default=0)
    language: Mapped[str | None] = mapped_column(String(16))
    speaker: Mapped[str | None] = mapped_column(String(255))
    start_timestamp: Mapped[float | None] = mapped_column(Float)
    end_timestamp: Mapped[float | None] = mapped_column(Float)
    chunk_metadata: Mapped[dict[str, Any]] = mapped_column("metadata", JSON, default=dict)

    document: Mapped[DocumentRecord] = relationship(back_populates="chunks")


class GenerationJobRecord(TimestampMixin, Base):
    """Workflow job state for the online generation flow."""

    __tablename__ = "jobs"

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    retrieval_attempts: Mapped[int] = mapped_column(default=0)
    generation_attempts: Mapped[int] = mapped_column(default=0)
    repair_attempts: Mapped[int] = mapped_column(default=0)
    error_message: Mapped[str | None] = mapped_column(Text)

    exports: Mapped[list[ExportRecord]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
    )
    questions: Mapped[list[QuestionRecord]] = relationship(back_populates="job")


class QuestionRecord(TimestampMixin, Base):
    """Validated or draft generated questions."""

    __tablename__ = "generated_questions"
    __table_args__ = (
        Index("ix_generated_questions_scope", "course_id", "module_id", "lesson_id"),
    )

    question_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSON, default=list)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    source_chunk_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    course_id: Mapped[str] = mapped_column(String(255), index=True)
    module_id: Mapped[str | None] = mapped_column(String(255), index=True)
    lesson_id: Mapped[str | None] = mapped_column(String(255), index=True)
    job_id: Mapped[str | None] = mapped_column(
        ForeignKey("jobs.job_id", ondelete="SET NULL"),
        index=True,
    )
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)

    validation_results: Mapped[list[ValidationResultRecord]] = relationship(
        back_populates="question_record",
        cascade="all, delete-orphan",
    )
    job: Mapped[GenerationJobRecord | None] = relationship(back_populates="questions")


class ValidationResultRecord(Base):
    """Validation outcomes for generated questions."""

    __tablename__ = "validation_results"
    __table_args__ = (Index("ix_validation_results_question_id", "question_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    question_id: Mapped[str] = mapped_column(
        ForeignKey("generated_questions.question_id", ondelete="CASCADE"),
        nullable=False,
    )
    grounded: Mapped[bool] = mapped_column(default=False)
    duplicate: Mapped[bool] = mapped_column(default=False)
    difficulty_match: Mapped[bool] = mapped_column(default=False)
    quality_score: Mapped[float] = mapped_column(Float, default=0.0)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    notes: Mapped[list[str]] = mapped_column(JSON, default=list)
    validated_at: Mapped[datetime] = mapped_column(default=utc_now)

    question_record: Mapped[QuestionRecord] = relationship(back_populates="validation_results")


class ExportRecord(Base):
    """Export metadata for downstream delivery artifacts."""

    __tablename__ = "exports"
    __table_args__ = (Index("ix_exports_job_id", "job_id"),)

    export_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    job_id: Mapped[str] = mapped_column(
        ForeignKey("jobs.job_id", ondelete="CASCADE"),
        nullable=False,
    )
    output_format: Mapped[str] = mapped_column(String(16), nullable=False)
    location: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="completed", nullable=False)
    question_count: Mapped[int] = mapped_column(default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=utc_now)

    job: Mapped[GenerationJobRecord] = relationship(back_populates="exports")
