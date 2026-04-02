from __future__ import annotations

import logging
from dataclasses import dataclass, field

from agentic_rag_question_generation.agent.coordinator import CoordinatorAgent
from agentic_rag_question_generation.agent.export import ExportAgent
from agentic_rag_question_generation.agent.generation import GenerationAgent
from agentic_rag_question_generation.agent.validation import ValidationAgent
from agentic_rag_question_generation.core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    ValidationDecision,
)
from agentic_rag_question_generation.core.enums import (
    ContextCritiqueDecision,
    JobState,
    ValidationAction,
)
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.db.repositories import (
    ExportRepository,
    JobRepository,
    QuestionRepository,
    ValidationRepository,
)
from agentic_rag_question_generation.generation.service import GenerationService
from agentic_rag_question_generation.generation.tools import ExportTool
from agentic_rag_question_generation.infra.adapters import (
    InMemoryDuplicateDetectionAdapter,
    JsonCsvExportAdapter,
    MockGenerationAdapter,
)
from agentic_rag_question_generation.retrieval.models import ContextCritiqueResult
from agentic_rag_question_generation.validation.service import ValidationService
from agentic_rag_question_generation.validation.tools import DuplicateDetectionTool


@dataclass(slots=True)
class StubRetrievalAgent:
    contexts: list[ContextPackage]
    critique_inputs: list[ContextCritiqueResult | None] = field(default_factory=list)
    calls: int = 0

    def retrieve(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
        limit: int | None = None,
    ) -> ContextPackage:
        del request, query_override, limit
        self.critique_inputs.append(critique_result)
        context = self.contexts[min(self.calls, len(self.contexts) - 1)]
        self.calls += 1
        return context


@dataclass(slots=True)
class StubContextCritic:
    results: list[ContextCritiqueResult]
    calls: int = 0

    def critique(self, context: ContextPackage) -> ContextCritiqueResult:
        del context
        result = self.results[min(self.calls, len(self.results) - 1)]
        self.calls += 1
        return result

    def assess(self, context: ContextPackage) -> ContextCritiqueDecision:
        return self.critique(context).decision


@dataclass(slots=True)
class StubGenerationAgent:
    batches: list[list[GeneratedQuestion]]
    calls: int = 0

    def generate(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> list[GeneratedQuestion]:
        del request, context
        batch = self.batches[min(self.calls, len(self.batches) - 1)]
        self.calls += 1
        return batch


@dataclass(slots=True)
class StubValidationAgent:
    planned_actions: list[list[ValidationAction]]
    calls: int = 0

    def validate(
        self,
        request: GenerationRequest,
        questions: list[GeneratedQuestion],
        context: ContextPackage,
    ) -> list[ValidationDecision]:
        del request, context
        actions = self.planned_actions[min(self.calls, len(self.planned_actions) - 1)]
        self.calls += 1
        return [
            ValidationDecision(
                question_id=question.question_id,
                grounded=action is not ValidationAction.RETRY_RETRIEVAL,
                duplicate=action is ValidationAction.DISCARD,
                difficulty_match=action is not ValidationAction.REPAIR_GENERATION,
                quality_score=_quality_for_action(action),
                decision=action,
                notes=[action.value],
            )
            for question, action in zip(questions, actions, strict=True)
        ]


def _quality_for_action(action: ValidationAction) -> float:
    if action is ValidationAction.APPROVE:
        return 0.95
    if action is ValidationAction.REPAIR_GENERATION:
        return 0.7
    if action is ValidationAction.RETRY_GENERATION:
        return 0.45
    if action is ValidationAction.RETRY_RETRIEVAL:
        return 0.2
    return 0.1


def _build_context(*, request_query: str = "balanced trees lookup") -> ContextPackage:
    return ContextPackage(
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        retrieval_query=request_query,
        selected_chunk_ids=["chunk-1", "chunk-2"],
        context_text=(
            "[chunk-1] Balanced trees keep lookup time predictable for large datasets.\n\n"
            "[chunk-2] Rotations restore balance after insertions and deletions."
        ),
        token_count=18,
    )


def _build_request(*, question_count: int = 2) -> GenerationRequest:
    return GenerationRequest(
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
        question_count=question_count,
        question_types=["mcq", "short_answer"] if question_count > 1 else ["short_answer"],
        difficulty="medium",
        output_format="json",
    )


def _build_question(
    *,
    question_text: str,
    answer: str,
    explanation: str,
    source_chunk_ids: list[str],
) -> GeneratedQuestion:
    return GeneratedQuestion(
        question_type="short_answer",
        question=question_text,
        answer=answer,
        explanation=explanation,
        difficulty="medium",
        source_chunk_ids=source_chunk_ids,
        course_id="course-123",
        module_id="module-1",
        lesson_id="lesson-1",
    )


def _build_export_agent(db_session_manager, *, export_directory) -> ExportAgent:
    return ExportAgent(
        export_tool=ExportTool(formatter=JsonCsvExportAdapter()),
        settings=Settings(export_directory=export_directory),
        question_repository=QuestionRepository(db_session_manager),
        validation_repository=ValidationRepository(db_session_manager),
        export_repository=ExportRepository(db_session_manager),
    )


def test_happy_path_workflow_persists_and_exports_approved_outputs(
    db_session_manager,
    tmp_path,
    caplog,
) -> None:
    caplog.set_level(logging.INFO)
    export_agent = _build_export_agent(
        db_session_manager,
        export_directory=tmp_path / "exports",
    )
    coordinator = CoordinatorAgent(
        retrieval_agent=StubRetrievalAgent([_build_context()]),
        context_critic=StubContextCritic(
            [ContextCritiqueResult(decision=ContextCritiqueDecision.SUFFICIENT)]
        ),
        generation_agent=GenerationAgent(service=GenerationService(provider=MockGenerationAdapter())),
        validation_agent=ValidationAgent(
            service=ValidationService(
                duplicate_detection_tool=DuplicateDetectionTool(
                    provider=InMemoryDuplicateDetectionAdapter(similarity_threshold=0.8)
                )
            )
        ),
        export_agent=export_agent,
        settings=Settings(export_directory=tmp_path / "exports"),
        job_repository=JobRepository(db_session_manager),
    )

    result = coordinator.coordinate(_build_request())

    persisted_job = JobRepository(db_session_manager).get_job(result.job.job_id)
    stored_questions = QuestionRepository(db_session_manager).list_by_scope(course_id="course-123")
    stored_exports = ExportRepository(db_session_manager).list_by_job_id(result.job.job_id)

    assert result.job.status is persisted_job.status is JobState.COMPLETED
    assert len(result.approved_questions) == 2
    assert len(stored_questions) == 2
    assert len(stored_exports) == 1
    assert result.export_artifact is not None
    assert "chunk-1" in result.export_artifact.payload
    assert any(
        hasattr(record, "request_id") and hasattr(record, "job_id")
        for record in caplog.records
    )


def test_retrieval_retry_loop_retries_until_context_is_sufficient(
    db_session_manager,
    tmp_path,
) -> None:
    retrieval_agent = StubRetrievalAgent([_build_context(), _build_context()])
    coordinator = CoordinatorAgent(
        retrieval_agent=retrieval_agent,
        context_critic=StubContextCritic(
            [
                ContextCritiqueResult(
                    decision=ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL,
                    recommended_filters={"lesson_id": None},
                ),
                ContextCritiqueResult(decision=ContextCritiqueDecision.SUFFICIENT),
            ]
        ),
        generation_agent=GenerationAgent(service=GenerationService(provider=MockGenerationAdapter())),
        validation_agent=ValidationAgent(
            service=ValidationService(
                duplicate_detection_tool=DuplicateDetectionTool(
                    provider=InMemoryDuplicateDetectionAdapter(similarity_threshold=0.8)
                )
            )
        ),
        export_agent=_build_export_agent(db_session_manager, export_directory=tmp_path / "exports"),
        settings=Settings(export_directory=tmp_path / "exports", retrieval_retry_limit=2),
        job_repository=JobRepository(db_session_manager),
    )

    result = coordinator.coordinate(_build_request(question_count=1))

    assert retrieval_agent.calls == 2
    assert result.job.retrieval_attempts == 1
    assert result.job.status is JobState.COMPLETED


def test_generation_repair_loop_retries_generation_within_limit(
    db_session_manager,
    tmp_path,
) -> None:
    generation_agent = StubGenerationAgent(
        batches=[
            [
                _build_question(
                    question_text="What restores balance after updates?",
                    answer="Rotations restore balance after insertions and deletions.",
                    explanation="Rotations restore balance after updates.",
                    source_chunk_ids=["chunk-2"],
                )
            ],
            [
                _build_question(
                    question_text="What restores balance after updates in the lesson?",
                    answer="Rotations restore balance after insertions and deletions.",
                    explanation=(
                        "Chunk two states that rotations restore balance after insertions "
                        "and deletions in the lesson evidence."
                    ),
                    source_chunk_ids=["chunk-2"],
                )
            ],
        ]
    )
    validation_agent = StubValidationAgent(
        planned_actions=[
            [ValidationAction.REPAIR_GENERATION],
            [ValidationAction.APPROVE],
        ]
    )
    coordinator = CoordinatorAgent(
        retrieval_agent=StubRetrievalAgent([_build_context()]),
        context_critic=StubContextCritic(
            [ContextCritiqueResult(decision=ContextCritiqueDecision.SUFFICIENT)]
        ),
        generation_agent=generation_agent,
        validation_agent=validation_agent,
        export_agent=_build_export_agent(db_session_manager, export_directory=tmp_path / "exports"),
        settings=Settings(export_directory=tmp_path / "exports", repair_retry_limit=1),
        job_repository=JobRepository(db_session_manager),
    )

    result = coordinator.coordinate(_build_request(question_count=1))

    assert generation_agent.calls == 2
    assert result.job.repair_attempts == 1
    assert result.job.status is JobState.COMPLETED


def test_validation_triggered_retrieval_retry_restarts_retrieval(
    db_session_manager,
    tmp_path,
) -> None:
    retrieval_agent = StubRetrievalAgent(
        [
            _build_context(request_query="balanced trees"),
            _build_context(request_query="broader search"),
        ]
    )
    coordinator = CoordinatorAgent(
        retrieval_agent=retrieval_agent,
        context_critic=StubContextCritic(
            [
                ContextCritiqueResult(decision=ContextCritiqueDecision.SUFFICIENT),
                ContextCritiqueResult(decision=ContextCritiqueDecision.SUFFICIENT),
            ]
        ),
        generation_agent=StubGenerationAgent(
            batches=[
                [
                    _build_question(
                        question_text="What unsupported claim appears?",
                        answer="Hash tables guarantee balance without rotations.",
                        explanation="Unsupported claim.",
                        source_chunk_ids=["chunk-1"],
                    )
                ],
                [
                    _build_question(
                        question_text="What keeps lookup time predictable in the lesson?",
                        answer="Balanced trees keep lookup time predictable for large datasets.",
                        explanation=(
                            "Chunk one states balanced trees keep lookup time predictable "
                            "for large datasets in the lesson evidence."
                        ),
                        source_chunk_ids=["chunk-1"],
                    )
                ],
            ]
        ),
        validation_agent=StubValidationAgent(
            planned_actions=[
                [ValidationAction.RETRY_RETRIEVAL],
                [ValidationAction.APPROVE],
            ]
        ),
        export_agent=_build_export_agent(db_session_manager, export_directory=tmp_path / "exports"),
        settings=Settings(export_directory=tmp_path / "exports", retrieval_retry_limit=1),
        job_repository=JobRepository(db_session_manager),
    )

    result = coordinator.coordinate(_build_request(question_count=1))

    assert retrieval_agent.calls == 2
    assert retrieval_agent.critique_inputs[1] is not None
    assert (
        retrieval_agent.critique_inputs[1].decision
        is ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL
    )
    assert result.job.retrieval_attempts == 1
    assert result.job.status is JobState.COMPLETED


def test_limit_exhaustion_marks_job_failed_and_skips_export(
    db_session_manager,
    tmp_path,
) -> None:
    retrieval_agent = StubRetrievalAgent([_build_context(), _build_context()])
    coordinator = CoordinatorAgent(
        retrieval_agent=retrieval_agent,
        context_critic=StubContextCritic(
            [
                ContextCritiqueResult(
                    decision=ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL,
                    recommended_filters={"lesson_id": None},
                ),
                ContextCritiqueResult(
                    decision=ContextCritiqueDecision.NEEDS_QUERY_REWRITE,
                    recommended_query="trees rotations lesson",
                ),
            ]
        ),
        generation_agent=GenerationAgent(service=GenerationService(provider=MockGenerationAdapter())),
        validation_agent=ValidationAgent(
            service=ValidationService(
                duplicate_detection_tool=DuplicateDetectionTool(
                    provider=InMemoryDuplicateDetectionAdapter(similarity_threshold=0.8)
                )
            )
        ),
        export_agent=_build_export_agent(db_session_manager, export_directory=tmp_path / "exports"),
        settings=Settings(export_directory=tmp_path / "exports", retrieval_retry_limit=1),
        job_repository=JobRepository(db_session_manager),
    )

    result = coordinator.coordinate(_build_request(question_count=1))

    persisted_job = JobRepository(db_session_manager).get_job(result.job.job_id)
    stored_questions = QuestionRepository(db_session_manager).list_by_scope(course_id="course-123")
    stored_exports = ExportRepository(db_session_manager).list_by_job_id(result.job.job_id)

    assert retrieval_agent.calls == 2
    assert result.export_artifact is None
    assert result.approved_questions == []
    assert result.job.status is persisted_job.status is JobState.FAILED
    assert stored_questions == []
    assert stored_exports == []
