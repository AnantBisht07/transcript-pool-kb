"""Interface-first contracts for providers, adapters, and repositories."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol, runtime_checkable
from uuid import UUID

from .contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    JobStatus,
    ProviderHealthReport,
    TranscriptChunk,
    ValidationDecision,
)
from .enums import DifficultyLevel, ExportStatus, OutputFormat, SourceContentType


@runtime_checkable
class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Return vector embeddings for each input text."""


@runtime_checkable
class VectorStoreAdapter(Protocol):
    def upsert_chunks(
        self,
        chunks: Sequence[TranscriptChunk],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        """Persist transcript chunks and their embeddings."""

    def query_by_vector(
        self,
        query_vector: Sequence[float],
        *,
        filters: Mapping[str, object] | None = None,
        limit: int = 10,
    ) -> list[TranscriptChunk]:
        """Return candidate chunks for a vector similarity query."""


@runtime_checkable
class RerankerProvider(Protocol):
    def rerank(self, query: str, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        """Return chunks ordered by relevance for the query."""


RerankProvider = RerankerProvider


@runtime_checkable
class GenerationProvider(Protocol):
    def generate_questions(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> list[GeneratedQuestion]:
        """Generate schema-valid question objects from grounded context."""


@runtime_checkable
class DuplicateDetectionProvider(Protocol):
    def find_duplicates(self, questions: Sequence[GeneratedQuestion]) -> list[str]:
        """Return identifiers or hashes for detected duplicate questions."""


@runtime_checkable
class DifficultyVerifier(Protocol):
    def matches(
        self,
        question: GeneratedQuestion,
        requested_difficulty: DifficultyLevel,
        context: ContextPackage,
    ) -> bool:
        """Return whether the question matches the requested difficulty."""


@runtime_checkable
class ExportFormatter(Protocol):
    def to_json(self, questions: Sequence[GeneratedQuestion]) -> str:
        """Serialize questions as JSON."""

    def to_csv(self, questions: Sequence[GeneratedQuestion]) -> str:
        """Serialize questions as CSV."""


@runtime_checkable
class ProviderHealthCheckerProtocol(Protocol):
    def check_all(self) -> ProviderHealthReport:
        """Return connectivity health for the configured model providers."""


@runtime_checkable
class TranscriptRepositoryProtocol(Protocol):
    def add_chunks(self, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        """Persist transcript chunks for a source document."""

    def list_chunks(
        self,
        *,
        course_id: str,
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> list[TranscriptChunk]:
        """List chunks within a course, module, or lesson scope."""


@runtime_checkable
class ChunkRepositoryProtocol(Protocol):
    def add_many(self, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        """Persist transcript chunks."""

    def get_by_ids(self, chunk_ids: Sequence[str]) -> list[TranscriptChunk]:
        """Load chunks by their identifiers."""

    def list_by_scope(
        self,
        *,
        course_id: str,
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> list[TranscriptChunk]:
        """List chunks within a requested scope."""

    def delete_by_document(self, document_id: str) -> int:
        """Delete chunks for a source document and return the affected count."""


@runtime_checkable
class DocumentRepositoryProtocol(Protocol):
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
        """Persist source document metadata."""

    def get_document(self, document_id: str) -> dict[str, object] | None:
        """Load source document metadata."""

    def exists(self, document_id: str) -> bool:
        """Return whether the document already exists."""

    def delete(self, document_id: str) -> bool:
        """Delete a document record."""


@runtime_checkable
class JobRepositoryProtocol(Protocol):
    def create_job(self, job: JobStatus) -> JobStatus:
        """Create a workflow job record."""

    def get_job(self, job_id: UUID) -> JobStatus | None:
        """Fetch a job status record by identifier."""

    def update_job(self, job: JobStatus) -> JobStatus:
        """Persist the latest job status."""

    def delete_job(self, job_id: UUID) -> bool:
        """Delete a job status record."""


@runtime_checkable
class QuestionRepositoryProtocol(Protocol):
    def add_many(
        self,
        questions: Sequence[GeneratedQuestion],
        *,
        job_id: UUID | None = None,
    ) -> list[GeneratedQuestion]:
        """Persist validated questions."""

    def list_by_scope(
        self,
        *,
        course_id: str,
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> list[GeneratedQuestion]:
        """List stored questions within a requested scope."""

    def get_by_ids(self, question_ids: Sequence[UUID]) -> list[GeneratedQuestion]:
        """Load questions by their identifiers."""

    def list_by_job_id(self, job_id: UUID) -> list[GeneratedQuestion]:
        """Load questions produced for a workflow job."""

    def delete_by_ids(self, question_ids: Sequence[UUID]) -> int:
        """Delete questions by identifier and return the affected count."""


@runtime_checkable
class ValidationRepositoryProtocol(Protocol):
    def add_many(self, results: Sequence[ValidationDecision]) -> list[ValidationDecision]:
        """Persist validation results."""

    def list_by_question_ids(self, question_ids: Sequence[UUID]) -> list[ValidationDecision]:
        """Load validation results for the supplied question identifiers."""

    def delete_by_question_ids(self, question_ids: Sequence[UUID]) -> int:
        """Delete validation results and return the affected count."""


@runtime_checkable
class ExportRepositoryProtocol(Protocol):
    def record_export(
        self,
        *,
        job_id: UUID,
        output_format: OutputFormat,
        location: str,
        status: ExportStatus = ExportStatus.COMPLETED,
        question_count: int = 0,
    ) -> dict[str, object]:
        """Persist metadata about an export artifact."""

    def list_by_job_id(self, job_id: UUID) -> list[dict[str, object]]:
        """Load export metadata for a job."""

    def delete_by_job_id(self, job_id: UUID) -> int:
        """Delete exports for a job and return the affected count."""
