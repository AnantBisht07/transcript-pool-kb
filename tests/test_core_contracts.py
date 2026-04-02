from __future__ import annotations

from datetime import timedelta

import pytest
from pydantic import ValidationError

from agentic_rag_question_generation.core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    JobStatus,
    TranscriptChunk,
    ValidationDecision,
    utc_now,
)
from agentic_rag_question_generation.core.enums import (
    DifficultyLevel,
    JobState,
    OutputFormat,
    QuestionStatus,
    QuestionType,
    SourceContentType,
    ValidationAction,
)


def test_generation_request_parses_enums() -> None:
    request = GenerationRequest(
        course_id="course-123",
        module_id="module-03",
        question_count=20,
        question_types=["mcq", "short_answer"],
        difficulty="hard",
        output_format="csv",
    )

    assert request.question_types == [QuestionType.MCQ, QuestionType.SHORT_ANSWER]
    assert request.difficulty is DifficultyLevel.HARD
    assert request.output_format is OutputFormat.CSV


def test_transcript_chunk_rejects_inverted_timestamps() -> None:
    with pytest.raises(ValidationError):
        TranscriptChunk(
            chunk_id="chunk-1",
            document_id="doc-1",
            course_id="course-123",
            source_type="pdf",
            text="Some transcript text.",
            start_timestamp=42.0,
            end_timestamp=10.0,
        )


def test_context_package_rejects_negative_token_count() -> None:
    with pytest.raises(ValidationError):
        ContextPackage(
            course_id="course-123",
            retrieval_query="binary tree traversal",
            token_count=-1,
        )


def test_generated_question_validates_mcq_requirements() -> None:
    question = GeneratedQuestion(
        question_type="mcq",
        question="What does inorder traversal visit first?",
        options=["The root", "The left subtree"],
        answer="The left subtree",
        explanation="Inorder traversal visits the left subtree before the root.",
        difficulty="medium",
        source_chunk_ids=["chunk-12"],
        course_id="course-123",
    )

    assert question.question_type is QuestionType.MCQ
    assert question.status is QuestionStatus.DRAFT


def test_generated_question_rejects_invalid_options() -> None:
    with pytest.raises(ValidationError):
        GeneratedQuestion(
            question_type="short_answer",
            question="Define inorder traversal.",
            options=["A", "B"],
            answer="It visits left subtree, root, then right subtree.",
            explanation="The order is left-root-right.",
            difficulty="easy",
            source_chunk_ids=["chunk-12"],
            course_id="course-123",
        )


def test_validation_decision_quality_score_is_bounded() -> None:
    decision = ValidationDecision(
        question_id=GeneratedQuestion(
            question_type="mcq",
            question="Which node is visited last in inorder traversal?",
            options=["Leftmost node", "Rightmost node"],
            answer="Rightmost node",
            explanation="The right subtree is visited last in inorder traversal.",
            difficulty="medium",
            source_chunk_ids=["chunk-15"],
            course_id="course-123",
        ).question_id,
        grounded=True,
        difficulty_match=True,
        quality_score=0.92,
        decision=ValidationAction.APPROVE,
    )

    assert decision.quality_score == pytest.approx(0.92)

    with pytest.raises(ValidationError):
        ValidationDecision(question_id=decision.question_id, quality_score=1.1)


def test_job_status_validates_timestamp_order() -> None:
    created_at = utc_now()

    with pytest.raises(ValidationError):
        JobStatus(
            status=JobState.FAILED,
            created_at=created_at,
            updated_at=created_at - timedelta(seconds=1),
        )


def test_transcript_chunk_parses_source_type() -> None:
    chunk = TranscriptChunk(
        chunk_id="chunk-2",
        document_id="doc-2",
        course_id="course-123",
        source_type="srt",
        text="Caption transcript text.",
    )

    assert chunk.source_type is SourceContentType.SRT

