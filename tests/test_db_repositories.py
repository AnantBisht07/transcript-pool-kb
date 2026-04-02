from __future__ import annotations

from agentic_rag_question_generation.core.contracts import (
    GeneratedQuestion,
    JobStatus,
    TranscriptChunk,
    ValidationDecision,
)
from agentic_rag_question_generation.core.enums import (
    DifficultyLevel,
    ExportStatus,
    JobState,
    OutputFormat,
    QuestionStatus,
    QuestionType,
    SourceContentType,
    ValidationAction,
)
from agentic_rag_question_generation.db.repositories import (
    ChunkRepository,
    DocumentRepository,
    ExportRepository,
    JobRepository,
    QuestionRepository,
    ValidationRepository,
)


def test_document_and_chunk_repository_crud(db_session_manager) -> None:
    document_repository = DocumentRepository(db_session_manager)
    chunk_repository = ChunkRepository(db_session_manager)

    stored_document = document_repository.add_document(
        document_id="doc-1",
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        source_type=SourceContentType.TXT,
        source_uri="file:///tmp/doc-1.txt",
        metadata={"title": "Lesson 1"},
    )

    assert stored_document["document_id"] == "doc-1"
    assert document_repository.exists("doc-1") is True
    assert document_repository.get_document("doc-1") is not None

    chunk = TranscriptChunk(
        chunk_id="chunk-1",
        document_id="doc-1",
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        source_type=SourceContentType.TXT,
        text="A balanced binary tree keeps lookups efficient.",
        position=0,
        metadata={"speaker": "Instructor"},
    )

    stored_chunks = chunk_repository.add_many([chunk])

    assert [item.chunk_id for item in stored_chunks] == ["chunk-1"]
    assert [item.chunk_id for item in chunk_repository.get_by_ids(["chunk-1"])] == ["chunk-1"]
    assert [
        item.chunk_id for item in chunk_repository.list_by_scope(course_id="course-123")
    ] == ["chunk-1"]
    assert chunk_repository.delete_by_document("doc-1") == 1
    assert chunk_repository.get_by_ids(["chunk-1"]) == []
    assert document_repository.delete("doc-1") is True


def test_job_question_validation_and_export_repository_crud(db_session_manager) -> None:
    document_repository = DocumentRepository(db_session_manager)
    question_repository = QuestionRepository(db_session_manager)
    validation_repository = ValidationRepository(db_session_manager)
    export_repository = ExportRepository(db_session_manager)
    job_repository = JobRepository(db_session_manager)

    document_repository.add_document(
        document_id="doc-2",
        course_id="course-123",
        source_type=SourceContentType.PDF,
        metadata={"title": "Module Handout"},
    )

    job = JobStatus(status=JobState.PLANNING)
    created_job = job_repository.create_job(job)

    assert created_job.status is JobState.PLANNING
    assert job_repository.get_job(created_job.job_id) is not None

    updated_job = created_job.model_copy(
        update={
            "status": JobState.VALIDATING,
            "generation_attempts": 1,
        }
    )
    persisted_job = job_repository.update_job(updated_job)

    assert persisted_job.status is JobState.VALIDATING
    assert persisted_job.generation_attempts == 1

    question = GeneratedQuestion(
        question_type=QuestionType.MCQ,
        question="What does a balanced binary tree improve?",
        options=["Traversal order", "Lookup efficiency"],
        answer="Lookup efficiency",
        explanation="A balanced tree avoids extreme depth and improves lookup performance.",
        difficulty=DifficultyLevel.MEDIUM,
        source_chunk_ids=["chunk-2"],
        course_id="course-123",
        quality_score=0.9,
        status=QuestionStatus.APPROVED,
    )
    stored_question = question_repository.add_many(
        [question],
        job_id=created_job.job_id,
    )[0]

    assert (
        question_repository.get_by_ids([stored_question.question_id])[0].question
        == question.question
    )
    assert (
        question_repository.list_by_scope(course_id="course-123")[0].question_id
        == stored_question.question_id
    )
    assert (
        question_repository.list_by_job_id(created_job.job_id)[0].question_id
        == stored_question.question_id
    )

    validation = ValidationDecision(
        question_id=stored_question.question_id,
        grounded=True,
        difficulty_match=True,
        quality_score=0.9,
        decision=ValidationAction.APPROVE,
        notes=["Grounded in chunk-2"],
    )
    stored_validation = validation_repository.add_many([validation])[0]

    assert (
        validation_repository.list_by_question_ids([stored_question.question_id])[0].question_id
        == stored_validation.question_id
    )

    export = export_repository.record_export(
        job_id=created_job.job_id,
        output_format=OutputFormat.JSON,
        location="/tmp/export-1.json",
        status=ExportStatus.COMPLETED,
        question_count=1,
    )

    assert export["job_id"] == str(created_job.job_id)
    assert export["status"] is ExportStatus.COMPLETED
    assert export["question_count"] == 1
    assert (
        export_repository.list_by_job_id(created_job.job_id)[0]["location"]
        == "/tmp/export-1.json"
    )

    assert validation_repository.delete_by_question_ids([stored_question.question_id]) == 1
    assert question_repository.delete_by_ids([stored_question.question_id]) == 1
    assert export_repository.delete_by_job_id(created_job.job_id) == 1
    assert job_repository.delete_job(created_job.job_id) is True
