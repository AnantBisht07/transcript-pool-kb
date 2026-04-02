from __future__ import annotations

import pytest
from pydantic import ValidationError

from agentic_rag_question_generation.agent.generation import GenerationAgent
from agentic_rag_question_generation.agent.validation import ValidationAgent
from agentic_rag_question_generation.core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
)
from agentic_rag_question_generation.core.enums import (
    DifficultyLevel,
    QuestionType,
    ValidationAction,
)
from agentic_rag_question_generation.generation.service import GenerationService
from agentic_rag_question_generation.infra.adapters import (
    InMemoryDuplicateDetectionAdapter,
    MockGenerationAdapter,
)
from agentic_rag_question_generation.validation.service import ValidationService
from agentic_rag_question_generation.validation.tools import (
    DefaultDifficultyVerifier,
    DuplicateDetectionTool,
)


class InvalidQuestionProvider:
    def generate_questions(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> list[GeneratedQuestion]:
        del request, context
        return [
            GeneratedQuestion.model_construct(
                question_type=QuestionType.MCQ,
                question="Broken question",
                options=["Only one option"],
                answer="Only one option",
                explanation="Broken explanation",
                difficulty=DifficultyLevel.MEDIUM,
                source_chunk_ids=["chunk-1"],
                course_id="course-123",
                module_id="module-1",
                lesson_id="lesson-1",
            )
        ]


class SelectiveDifficultyVerifier(DefaultDifficultyVerifier):
    def __init__(self, mismatched_ids: set[str] | None = None) -> None:
        self.mismatched_ids = mismatched_ids or set()

    def matches(
        self,
        question: GeneratedQuestion,
        requested_difficulty: DifficultyLevel,
        context: ContextPackage,
    ) -> bool:
        del requested_difficulty, context
        return str(question.question_id) not in self.mismatched_ids


def _build_context() -> ContextPackage:
    return ContextPackage(
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        retrieval_query="balanced trees lookup",
        selected_chunk_ids=["chunk-1", "chunk-2"],
        context_text=(
            "[chunk-1] Balanced trees keep lookup time predictable for large datasets.\n\n"
            "[chunk-2] Rotations restore balance after insertions and deletions."
        ),
        token_count=18,
    )


def _build_request() -> GenerationRequest:
    return GenerationRequest(
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        question_count=2,
        question_types=["mcq", "short_answer"],
        difficulty="medium",
    )


def _build_question(
    *,
    question_text: str,
    answer: str,
    explanation: str,
    source_chunk_ids: list[str],
    question_type: str = "short_answer",
) -> GeneratedQuestion:
    return GeneratedQuestion(
        question_type=question_type,
        question=question_text,
        options=[
            "Balanced trees keep lookup time predictable.",
            "Distractor option 1.",
            "Distractor option 2.",
        ]
        if question_type == "mcq"
        else [],
        answer=answer,
        explanation=explanation,
        difficulty="medium",
        source_chunk_ids=source_chunk_ids,
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
    )


def test_generation_agent_generates_schema_valid_questions() -> None:
    agent = GenerationAgent(service=GenerationService(provider=MockGenerationAdapter()))

    questions = agent.generate(_build_request(), _build_context())

    assert len(questions) == 2
    assert [question.question_type for question in questions] == ["mcq", "short_answer"]
    assert all(set(question.source_chunk_ids) <= {"chunk-1", "chunk-2"} for question in questions)


def test_generation_service_revalidates_provider_output() -> None:
    service = GenerationService(provider=InvalidQuestionProvider())

    with pytest.raises(ValidationError):
        service.generate(
            GenerationRequest(
                course_id="course-123",
                module_id="module-1",
                lesson_id="lesson-1",
                question_count=1,
                question_types=["mcq"],
                difficulty="medium",
            ),
            _build_context(),
        )


def test_duplicate_detection_tool_flags_duplicates() -> None:
    tool = DuplicateDetectionTool(
        provider=InMemoryDuplicateDetectionAdapter(similarity_threshold=0.8)
    )
    first = _build_question(
        question_text="What do balanced trees improve?",
        answer="Balanced trees improve lookup time predictability.",
        explanation="Balanced trees keep lookup time predictable for large datasets.",
        source_chunk_ids=["chunk-1"],
    )
    second = _build_question(
        question_text="What do balanced trees improve?",
        answer="Balanced trees improve lookup time predictability.",
        explanation="Balanced trees keep lookup time predictable for large datasets.",
        source_chunk_ids=["chunk-1"],
    )

    duplicates = tool.detect_duplicates([first, second])

    assert duplicates == {str(second.question_id)}


def test_validation_agent_branches_across_actions() -> None:
    approve_question = _build_question(
        question_text="What keeps lookup time predictable in the lesson material?",
        answer="Balanced trees keep lookup time predictable for large datasets.",
        explanation=(
            "Chunk one explicitly says balanced trees keep lookup time predictable "
            "for large datasets in the lesson evidence."
        ),
        source_chunk_ids=["chunk-1"],
    )
    repair_question = _build_question(
        question_text="What restores balance after updates in the lesson material?",
        answer="Rotations restore balance after insertions and deletions.",
        explanation=(
            "Chunk two states that rotations restore balance after insertions and deletions."
        ),
        source_chunk_ids=["chunk-2"],
    )
    retry_generation_question = _build_question(
        question_text="What keeps lookup time predictable?",
        answer="Balanced trees help lookup.",
        explanation="Balanced trees help.",
        source_chunk_ids=["chunk-1"],
    )
    retry_retrieval_question = _build_question(
        question_text="What unsupported claim appears in the lesson?",
        answer="Hash tables guarantee balance without rotations.",
        explanation="This answer is not present in the retrieved lesson evidence.",
        source_chunk_ids=["chunk-1"],
    )
    discard_question = _build_question(
        question_text="What keeps lookup time predictable in the lesson material?",
        answer="Balanced trees keep lookup time predictable for large datasets.",
        explanation=(
            "Chunk one explicitly says balanced trees keep lookup time predictable "
            "for large datasets in the lesson evidence."
        ),
        source_chunk_ids=["chunk-1"],
    )

    verifier = SelectiveDifficultyVerifier(mismatched_ids={str(repair_question.question_id)})
    agent = ValidationAgent(
        service=ValidationService(
            duplicate_detection_tool=DuplicateDetectionTool(
                provider=InMemoryDuplicateDetectionAdapter(similarity_threshold=0.8)
            ),
            difficulty_verifier=verifier,
        )
    )

    decisions = agent.validate(
        GenerationRequest(
            course_id="course-123",
            module_id="module-1",
            lesson_id="lesson-1",
            question_count=5,
            question_types=["short_answer"],
            difficulty="medium",
        ),
        [
            approve_question,
            repair_question,
            retry_generation_question,
            retry_retrieval_question,
            discard_question,
        ],
        _build_context(),
    )
    decision_by_id = {decision.question_id: decision for decision in decisions}

    assert decision_by_id[approve_question.question_id].decision is ValidationAction.APPROVE
    assert (
        decision_by_id[repair_question.question_id].decision
        is ValidationAction.REPAIR_GENERATION
    )
    assert (
        decision_by_id[retry_generation_question.question_id].decision
        is ValidationAction.RETRY_GENERATION
    )
    assert (
        decision_by_id[retry_retrieval_question.question_id].decision
        is ValidationAction.RETRY_RETRIEVAL
    )
    assert decision_by_id[discard_question.question_id].decision is ValidationAction.DISCARD
