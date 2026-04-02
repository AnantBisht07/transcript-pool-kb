"""Coordinator agent orchestration."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from ..core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    JobStatus,
    ValidationDecision,
    utc_now,
)
from ..core.enums import ContextCritiqueDecision, JobState, ValidationAction
from ..core.interfaces import JobRepositoryProtocol
from ..core.settings import Settings, get_settings
from ..retrieval.models import ContextCritiqueResult
from .context_critic import ContextCritic
from .export import ExportAgent, ExportArtifact
from .generation import GenerationAgent
from .retrieval import RetrievalAgent
from .validation import ValidationAgent

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ExecutionPlan:
    """High-level execution plan for an online generation run."""

    scope: str
    requested_question_count: int
    requested_question_types: list[str]
    difficulty: str
    retrieval_retry_limit: int
    generation_retry_limit: int
    repair_attempt_limit: int


@dataclass(slots=True)
class CoordinationResult:
    """Final outcome of a coordinator run."""

    request_id: UUID
    job: JobStatus
    plan: ExecutionPlan
    approved_questions: list[GeneratedQuestion]
    approved_decisions: list[ValidationDecision]
    export_artifact: ExportArtifact | None = None
    final_context: ContextPackage | None = None
    decision_log: list[str] = field(default_factory=list)


@dataclass(slots=True)
class CoordinatorAgent:
    """Top-level workflow orchestrator for the online agentic flow."""

    retrieval_agent: RetrievalAgent
    context_critic: ContextCritic
    generation_agent: GenerationAgent
    validation_agent: ValidationAgent
    export_agent: ExportAgent
    settings: Settings = field(default_factory=get_settings)
    job_repository: JobRepositoryProtocol | None = None

    def coordinate(self, request: GenerationRequest) -> CoordinationResult:
        request_id = uuid4()
        plan = self._build_execution_plan(request)
        job = self._create_job(request_id=request_id)
        return self._coordinate_with_job(request, plan=plan, job=job)

    def coordinate_for_job(
        self,
        request: GenerationRequest,
        job: JobStatus,
    ) -> CoordinationResult:
        plan = self._build_execution_plan(request)
        return self._coordinate_with_job(request, plan=plan, job=job)

    def _coordinate_with_job(
        self,
        request: GenerationRequest,
        *,
        plan: ExecutionPlan,
        job: JobStatus,
    ) -> CoordinationResult:
        request_id = job.request_id
        job = self._update_job(job, status=JobState.PLANNING, error_message=None)
        self._log_event(
            "workflow_plan_created",
            request_id=request_id,
            job_id=job.job_id,
            retry_count=0,
            decisions=[plan.scope],
        )
        approved_questions: list[GeneratedQuestion] = []
        approved_decisions: list[ValidationDecision] = []
        decision_log: list[str] = []
        critique_result: ContextCritiqueResult | None = None
        current_context: ContextPackage | None = None
        retrieval_retries = 0
        generation_retries = 0
        repair_attempts = 0
        failure_reason: str | None = None

        while len(approved_questions) < request.question_count:
            pending_request = request.model_copy(
                update={"question_count": request.question_count - len(approved_questions)}
            )

            if current_context is None:
                job = self._update_job(job, status=JobState.RETRIEVING)
                current_context = self.retrieval_agent.retrieve(
                    pending_request,
                    critique_result=critique_result,
                )
                critique_result = self.context_critic.critique(current_context)
                decision_log.append(critique_result.decision.value)
                self._log_event(
                    "context_critic_decision",
                    request_id=request_id,
                    job_id=job.job_id,
                    retry_count=retrieval_retries,
                    decisions=[critique_result.decision.value],
                )
                if critique_result.decision is not ContextCritiqueDecision.SUFFICIENT:
                    if retrieval_retries >= self.settings.retrieval_retry_limit:
                        failure_reason = "Retrieval retry limit reached before sufficient context."
                        break
                    retrieval_retries += 1
                    job = self._update_job(
                        job,
                        retrieval_attempts=retrieval_retries,
                    )
                    current_context = None
                    continue
                critique_result = None

            job = self._update_job(job, status=JobState.GENERATING)
            generated_questions = list(
                self.generation_agent.generate(pending_request, current_context)
            )
            validation_input = [*approved_questions, *generated_questions]
            job = self._update_job(job, status=JobState.VALIDATING)
            validation_decisions = list(
                self.validation_agent.validate(
                    pending_request,
                    validation_input,
                    current_context,
                )
            )[-len(generated_questions) :]
            batch_decisions = [decision.decision.value for decision in validation_decisions]
            decision_log.extend(batch_decisions)
            self._log_event(
                "validation_completed",
                request_id=request_id,
                job_id=job.job_id,
                retry_count=max(generation_retries, repair_attempts, retrieval_retries),
                decisions=batch_decisions,
            )

            approved_questions.extend(
                [
                    question
                    for question, decision in zip(
                        generated_questions,
                        validation_decisions,
                        strict=True,
                    )
                    if decision.decision is ValidationAction.APPROVE
                ]
            )
            approved_decisions.extend(
                [
                    decision
                    for decision in validation_decisions
                    if decision.decision is ValidationAction.APPROVE
                ]
            )

            if len(approved_questions) >= request.question_count:
                break

            if any(
                decision.decision is ValidationAction.RETRY_RETRIEVAL
                for decision in validation_decisions
            ):
                if retrieval_retries >= self.settings.retrieval_retry_limit:
                    failure_reason = (
                        "Retrieval retry limit reached after validation "
                        "requested new evidence."
                    )
                    break
                retrieval_retries += 1
                critique_result = self._build_validation_retry_recommendation(
                    request=request,
                    context=current_context,
                )
                job = self._update_job(
                    job,
                    retrieval_attempts=retrieval_retries,
                )
                current_context = None
                continue

            if any(
                decision.decision is ValidationAction.REPAIR_GENERATION
                for decision in validation_decisions
            ):
                if repair_attempts >= self.settings.repair_retry_limit:
                    failure_reason = "Generation repair attempt limit reached."
                    break
                repair_attempts += 1
                job = self._update_job(job, repair_attempts=repair_attempts)
                continue

            if any(
                decision.decision is ValidationAction.RETRY_GENERATION
                for decision in validation_decisions
            ) or len(approved_questions) < request.question_count:
                if generation_retries >= self.settings.generation_retry_limit:
                    failure_reason = "Generation retry limit reached."
                    break
                generation_retries += 1
                job = self._update_job(job, generation_attempts=generation_retries)
                continue

        export_artifact: ExportArtifact | None = None
        if approved_questions:
            job = self._update_job(job, status=JobState.EXPORTING)
            export_artifact = self.export_agent.export(
                job_id=job.job_id,
                request=request,
                questions=approved_questions,
                validation_decisions=approved_decisions,
            )
            job = self._update_job(job, status=JobState.COMPLETED)
        else:
            job = self._update_job(
                job,
                status=JobState.FAILED,
                error_message=failure_reason or "Workflow failed without approved outputs.",
            )

        return CoordinationResult(
            request_id=request_id,
            job=job,
            plan=plan,
            approved_questions=approved_questions,
            approved_decisions=approved_decisions,
            export_artifact=export_artifact,
            final_context=current_context,
            decision_log=decision_log,
        )

    def _build_execution_plan(self, request: GenerationRequest) -> ExecutionPlan:
        if request.lesson_id is not None:
            scope = "lesson"
        elif request.module_id is not None:
            scope = "module"
        else:
            scope = "course"
        return ExecutionPlan(
            scope=scope,
            requested_question_count=request.question_count,
            requested_question_types=[
                question_type.value for question_type in request.question_types
            ],
            difficulty=request.difficulty.value,
            retrieval_retry_limit=self.settings.retrieval_retry_limit,
            generation_retry_limit=self.settings.generation_retry_limit,
            repair_attempt_limit=self.settings.repair_retry_limit,
        )

    def _create_job(self, *, request_id: UUID) -> JobStatus:
        job = JobStatus(request_id=request_id, status=JobState.PLANNING)
        if self.job_repository is None:
            return job
        return self.job_repository.create_job(job)

    def _update_job(
        self,
        job: JobStatus,
        *,
        status: JobState | None = None,
        retrieval_attempts: int | None = None,
        generation_attempts: int | None = None,
        repair_attempts: int | None = None,
        error_message: str | None = None,
    ) -> JobStatus:
        updated_job = job.model_copy(
            update={
                "status": status or job.status,
                "retrieval_attempts": (
                    job.retrieval_attempts if retrieval_attempts is None else retrieval_attempts
                ),
                "generation_attempts": (
                    job.generation_attempts if generation_attempts is None else generation_attempts
                ),
                "repair_attempts": (
                    job.repair_attempts if repair_attempts is None else repair_attempts
                ),
                "error_message": error_message if error_message is not None else job.error_message,
                "updated_at": utc_now(),
            }
        )
        if self.job_repository is None:
            return updated_job
        return self.job_repository.update_job(updated_job)

    def _build_validation_retry_recommendation(
        self,
        *,
        request: GenerationRequest,
        context: ContextPackage | None,
    ) -> ContextCritiqueResult:
        recommended_filters: dict[str, object | None] = {"course_id": request.course_id}
        if request.lesson_id is not None:
            recommended_filters["lesson_id"] = None
        elif request.module_id is not None:
            recommended_filters["module_id"] = None
        return ContextCritiqueResult(
            decision=ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL,
            notes=["Validation indicated the retrieval evidence was insufficient."],
            recommended_query=context.retrieval_query if context is not None else None,
            recommended_filters=recommended_filters,
        )

    @staticmethod
    def _log_event(
        event_name: str,
        *,
        request_id: UUID,
        job_id: UUID,
        retry_count: int,
        decisions: list[str],
    ) -> None:
        logger.info(
            event_name,
            extra={
                "request_id": str(request_id),
                "job_id": str(job_id),
                "retry_count": retry_count,
                "decisions": decisions,
            },
        )
