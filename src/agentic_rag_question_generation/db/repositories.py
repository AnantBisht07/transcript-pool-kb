"""Repository implementations that hide SQLAlchemy details from the domain layer."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select

from ..core.contracts import GeneratedQuestion, JobStatus, TranscriptChunk, ValidationDecision
from ..core.enums import ExportStatus, OutputFormat, SourceContentType
from .models import (
    DocumentRecord,
    ExportRecord,
    GenerationJobRecord,
    QuestionRecord,
    TranscriptChunkRecord,
    ValidationResultRecord,
)
from .session import DatabaseSessionManager


def _ensure_utc_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _document_to_dict(record: DocumentRecord) -> dict[str, object]:
    return {
        "document_id": record.document_id,
        "course_id": record.course_id,
        "module_id": record.module_id,
        "lesson_id": record.lesson_id,
        "source_type": record.source_type,
        "source_uri": record.source_uri,
        "metadata": dict(record.document_metadata),
        "created_at": _ensure_utc_datetime(record.created_at),
        "updated_at": _ensure_utc_datetime(record.updated_at),
    }


def _chunk_to_model(record: TranscriptChunkRecord) -> TranscriptChunk:
    return TranscriptChunk(
        chunk_id=record.chunk_id,
        document_id=record.document_id,
        course_id=record.course_id,
        module_id=record.module_id,
        lesson_id=record.lesson_id,
        source_type=record.source_type,
        text=record.text,
        position=record.position,
        language=record.language,
        speaker=record.speaker,
        start_timestamp=record.start_timestamp,
        end_timestamp=record.end_timestamp,
        metadata=record.chunk_metadata or {},
    )


def _job_to_model(record: GenerationJobRecord) -> JobStatus:
    return JobStatus(
        job_id=UUID(record.job_id),
        request_id=UUID(record.request_id),
        status=record.status,
        retrieval_attempts=record.retrieval_attempts,
        generation_attempts=record.generation_attempts,
        repair_attempts=record.repair_attempts,
        error_message=record.error_message,
        created_at=_ensure_utc_datetime(record.created_at),
        updated_at=_ensure_utc_datetime(record.updated_at),
    )


def _question_to_model(record: QuestionRecord) -> GeneratedQuestion:
    return GeneratedQuestion(
        question_id=UUID(record.question_id),
        question_type=record.question_type,
        question=record.question,
        options=record.options or [],
        answer=record.answer,
        explanation=record.explanation,
        difficulty=record.difficulty,
        source_chunk_ids=record.source_chunk_ids or [],
        course_id=record.course_id,
        module_id=record.module_id,
        lesson_id=record.lesson_id,
        quality_score=record.quality_score,
        status=record.status,
        created_at=_ensure_utc_datetime(record.created_at),
    )


def _validation_to_model(record: ValidationResultRecord) -> ValidationDecision:
    return ValidationDecision(
        question_id=UUID(record.question_id),
        grounded=record.grounded,
        duplicate=record.duplicate,
        difficulty_match=record.difficulty_match,
        quality_score=record.quality_score,
        decision=record.decision,
        notes=record.notes or [],
        validated_at=_ensure_utc_datetime(record.validated_at),
    )


def _export_to_dict(record: ExportRecord) -> dict[str, object]:
    return {
        "export_id": record.export_id,
        "job_id": record.job_id,
        "output_format": OutputFormat(record.output_format),
        "location": record.location,
        "status": ExportStatus(record.status),
        "question_count": record.question_count,
        "created_at": _ensure_utc_datetime(record.created_at),
    }


@dataclass(slots=True)
class BaseRepository:
    """Base repository with isolated session ownership."""

    session_manager: DatabaseSessionManager


@dataclass(slots=True)
class TranscriptRepository(BaseRepository):
    """Compatibility wrapper for transcript-chunk persistence."""

    def add_chunks(self, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        return ChunkRepository(self.session_manager).add_many(chunks)

    def list_chunks(
        self,
        *,
        course_id: str,
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> list[TranscriptChunk]:
        return ChunkRepository(self.session_manager).list_by_scope(
            course_id=course_id,
            module_id=module_id,
            lesson_id=lesson_id,
        )


@dataclass(slots=True)
class DocumentRepository(BaseRepository):
    """Persistence access for document metadata."""

    def add_document(
        self,
        *,
        document_id: str,
        course_id: str,
        source_type: SourceContentType,
        module_id: str | None = None,
        lesson_id: str | None = None,
        source_uri: str | None = None,
        metadata: Mapping[str, object] | None = None,
    ) -> dict[str, object]:
        with self.session_manager.session() as session:
            record = session.merge(
                DocumentRecord(
                    document_id=document_id,
                    course_id=course_id,
                    module_id=module_id,
                    lesson_id=lesson_id,
                    source_type=source_type.value,
                    source_uri=source_uri,
                    document_metadata=dict(metadata or {}),
                )
            )
            session.flush()
            return _document_to_dict(record)

    def get_document(self, document_id: str) -> dict[str, object] | None:
        with self.session_manager.session() as session:
            record = session.get(DocumentRecord, document_id)
            return _document_to_dict(record) if record is not None else None

    def exists(self, document_id: str) -> bool:
        with self.session_manager.session() as session:
            return session.get(DocumentRecord, document_id) is not None

    def delete(self, document_id: str) -> bool:
        with self.session_manager.session() as session:
            record = session.get(DocumentRecord, document_id)
            if record is None:
                return False
            session.delete(record)
            return True


@dataclass(slots=True)
class ChunkRepository(BaseRepository):
    """Persistence access for transcript chunk metadata."""

    def add_many(self, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        with self.session_manager.session() as session:
            records = [
                session.merge(
                    TranscriptChunkRecord(
                        chunk_id=chunk.chunk_id,
                        document_id=chunk.document_id,
                        course_id=chunk.course_id,
                        module_id=chunk.module_id,
                        lesson_id=chunk.lesson_id,
                        source_type=chunk.source_type.value,
                        text=chunk.text,
                        position=chunk.position,
                        language=chunk.language,
                        speaker=chunk.speaker,
                        start_timestamp=chunk.start_timestamp,
                        end_timestamp=chunk.end_timestamp,
                        chunk_metadata=dict(chunk.metadata),
                    )
                )
                for chunk in chunks
            ]
            session.flush()
            return [_chunk_to_model(record) for record in records]

    def get_by_ids(self, chunk_ids: Sequence[str]) -> list[TranscriptChunk]:
        if not chunk_ids:
            return []
        with self.session_manager.session() as session:
            records = session.scalars(
                select(TranscriptChunkRecord).where(TranscriptChunkRecord.chunk_id.in_(chunk_ids))
            ).all()
            record_by_id = {record.chunk_id: record for record in records}
            return [
                _chunk_to_model(record_by_id[chunk_id])
                for chunk_id in chunk_ids
                if chunk_id in record_by_id
            ]

    def list_by_scope(
        self,
        *,
        course_id: str,
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> list[TranscriptChunk]:
        statement = select(TranscriptChunkRecord).where(
            TranscriptChunkRecord.course_id == course_id
        )
        if module_id is not None:
            statement = statement.where(TranscriptChunkRecord.module_id == module_id)
        if lesson_id is not None:
            statement = statement.where(TranscriptChunkRecord.lesson_id == lesson_id)
        statement = statement.order_by(
            TranscriptChunkRecord.position.asc(),
            TranscriptChunkRecord.chunk_id.asc(),
        )
        with self.session_manager.session() as session:
            return [_chunk_to_model(record) for record in session.scalars(statement).all()]

    def delete_by_document(self, document_id: str) -> int:
        with self.session_manager.session() as session:
            records = session.scalars(
                select(TranscriptChunkRecord).where(
                    TranscriptChunkRecord.document_id == document_id
                )
            ).all()
            count = len(records)
            for record in records:
                session.delete(record)
            return count


@dataclass(slots=True)
class JobRepository(BaseRepository):
    """Persistence access for workflow job state."""

    def create_job(self, job: JobStatus) -> JobStatus:
        with self.session_manager.session() as session:
            record = GenerationJobRecord(
                job_id=str(job.job_id),
                request_id=str(job.request_id),
                status=job.status.value,
                retrieval_attempts=job.retrieval_attempts,
                generation_attempts=job.generation_attempts,
                repair_attempts=job.repair_attempts,
                error_message=job.error_message,
                created_at=job.created_at,
                updated_at=job.updated_at,
            )
            session.add(record)
            session.flush()
            return _job_to_model(record)

    def get_job(self, job_id: UUID) -> JobStatus | None:
        with self.session_manager.session() as session:
            record = session.get(GenerationJobRecord, str(job_id))
            return _job_to_model(record) if record is not None else None

    def update_job(self, job: JobStatus) -> JobStatus:
        with self.session_manager.session() as session:
            record = session.get(GenerationJobRecord, str(job.job_id))
            if record is None:
                raise KeyError(f"Job '{job.job_id}' does not exist.")
            record.request_id = str(job.request_id)
            record.status = job.status.value
            record.retrieval_attempts = job.retrieval_attempts
            record.generation_attempts = job.generation_attempts
            record.repair_attempts = job.repair_attempts
            record.error_message = job.error_message
            record.created_at = job.created_at
            record.updated_at = job.updated_at
            session.flush()
            return _job_to_model(record)

    def delete_job(self, job_id: UUID) -> bool:
        with self.session_manager.session() as session:
            record = session.get(GenerationJobRecord, str(job_id))
            if record is None:
                return False
            session.delete(record)
            return True


@dataclass(slots=True)
class QuestionRepository(BaseRepository):
    """Persistence access for generated questions."""

    def add_many(
        self,
        questions: Sequence[GeneratedQuestion],
        *,
        job_id: UUID | None = None,
    ) -> list[GeneratedQuestion]:
        with self.session_manager.session() as session:
            records = [
                session.merge(
                    QuestionRecord(
                        question_id=str(question.question_id),
                        question_type=question.question_type.value,
                        question=question.question,
                        options=list(question.options),
                        answer=question.answer,
                        explanation=question.explanation,
                        difficulty=question.difficulty.value,
                        source_chunk_ids=list(question.source_chunk_ids),
                        course_id=question.course_id,
                        module_id=question.module_id,
                        lesson_id=question.lesson_id,
                        job_id=str(job_id) if job_id is not None else None,
                        quality_score=question.quality_score,
                        status=question.status.value,
                        created_at=question.created_at,
                    )
                )
                for question in questions
            ]
            session.flush()
            return [_question_to_model(record) for record in records]

    def list_by_scope(
        self,
        *,
        course_id: str,
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> list[GeneratedQuestion]:
        statement = select(QuestionRecord).where(QuestionRecord.course_id == course_id)
        if module_id is not None:
            statement = statement.where(QuestionRecord.module_id == module_id)
        if lesson_id is not None:
            statement = statement.where(QuestionRecord.lesson_id == lesson_id)
        statement = statement.order_by(
            QuestionRecord.created_at.asc(),
            QuestionRecord.question_id.asc(),
        )
        with self.session_manager.session() as session:
            return [_question_to_model(record) for record in session.scalars(statement).all()]

    def list_by_job_id(self, job_id: UUID) -> list[GeneratedQuestion]:
        statement = (
            select(QuestionRecord)
            .where(QuestionRecord.job_id == str(job_id))
            .order_by(QuestionRecord.created_at.asc(), QuestionRecord.question_id.asc())
        )
        with self.session_manager.session() as session:
            return [_question_to_model(record) for record in session.scalars(statement).all()]

    def get_by_ids(self, question_ids: Sequence[UUID]) -> list[GeneratedQuestion]:
        if not question_ids:
            return []
        question_id_strings = [str(question_id) for question_id in question_ids]
        with self.session_manager.session() as session:
            records = session.scalars(
                select(QuestionRecord).where(QuestionRecord.question_id.in_(question_id_strings))
            ).all()
            record_by_id = {record.question_id: record for record in records}
            return [
                _question_to_model(record_by_id[question_id])
                for question_id in question_id_strings
                if question_id in record_by_id
            ]

    def delete_by_ids(self, question_ids: Sequence[UUID]) -> int:
        if not question_ids:
            return 0
        question_id_strings = [str(question_id) for question_id in question_ids]
        with self.session_manager.session() as session:
            records = session.scalars(
                select(QuestionRecord).where(QuestionRecord.question_id.in_(question_id_strings))
            ).all()
            count = len(records)
            for record in records:
                session.delete(record)
            return count


@dataclass(slots=True)
class ValidationRepository(BaseRepository):
    """Persistence access for question validation results."""

    def add_many(self, results: Sequence[ValidationDecision]) -> list[ValidationDecision]:
        with self.session_manager.session() as session:
            records = [
                ValidationResultRecord(
                    question_id=str(result.question_id),
                    grounded=result.grounded,
                    duplicate=result.duplicate,
                    difficulty_match=result.difficulty_match,
                    quality_score=result.quality_score,
                    decision=result.decision.value,
                    notes=list(result.notes),
                    validated_at=result.validated_at,
                )
                for result in results
            ]
            session.add_all(records)
            session.flush()
            return [_validation_to_model(record) for record in records]

    def list_by_question_ids(self, question_ids: Sequence[UUID]) -> list[ValidationDecision]:
        if not question_ids:
            return []
        question_id_strings = [str(question_id) for question_id in question_ids]
        with self.session_manager.session() as session:
            statement = (
                select(ValidationResultRecord)
                .where(ValidationResultRecord.question_id.in_(question_id_strings))
                .order_by(
                    ValidationResultRecord.validated_at.asc(),
                    ValidationResultRecord.id.asc(),
                )
            )
            return [_validation_to_model(record) for record in session.scalars(statement).all()]

    def delete_by_question_ids(self, question_ids: Sequence[UUID]) -> int:
        if not question_ids:
            return 0
        question_id_strings = [str(question_id) for question_id in question_ids]
        with self.session_manager.session() as session:
            records = session.scalars(
                select(ValidationResultRecord).where(ValidationResultRecord.question_id.in_(question_id_strings))
            ).all()
            count = len(records)
            for record in records:
                session.delete(record)
            return count


@dataclass(slots=True)
class ExportRepository(BaseRepository):
    """Persistence access for export artifacts."""

    def record_export(
        self,
        *,
        job_id: UUID,
        output_format: OutputFormat,
        location: str,
        status: ExportStatus = ExportStatus.COMPLETED,
        question_count: int = 0,
    ) -> dict[str, object]:
        with self.session_manager.session() as session:
            record = ExportRecord(
                export_id=str(uuid4()),
                job_id=str(job_id),
                output_format=output_format.value,
                location=location,
                status=status.value,
                question_count=question_count,
            )
            session.add(record)
            session.flush()
            return _export_to_dict(record)

    def list_by_job_id(self, job_id: UUID) -> list[dict[str, object]]:
        with self.session_manager.session() as session:
            statement = (
                select(ExportRecord)
                .where(ExportRecord.job_id == str(job_id))
                .order_by(ExportRecord.created_at.asc(), ExportRecord.export_id.asc())
            )
            return [_export_to_dict(record) for record in session.scalars(statement).all()]

    def delete_by_job_id(self, job_id: UUID) -> int:
        with self.session_manager.session() as session:
            records = session.scalars(
                select(ExportRecord).where(ExportRecord.job_id == str(job_id))
            ).all()
            count = len(records)
            for record in records:
                session.delete(record)
            return count
