"""Question generation workflow coordination."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.contracts import ContextPackage, GeneratedQuestion, GenerationRequest
from ..core.enums import QuestionType
from ..core.interfaces import GenerationProvider
from ..core.settings import Settings, get_settings
from ..infra.factories import build_generation_provider

_SUPPORTED_QUESTION_TYPES = {QuestionType.MCQ, QuestionType.SHORT_ANSWER}


@dataclass(slots=True)
class GenerationService:
    """Coordinates generation providers for structured output creation."""

    provider: GenerationProvider | None = None
    settings: Settings = field(default_factory=get_settings)

    def __post_init__(self) -> None:
        if self.provider is None:
            self.provider = build_generation_provider(self.settings)

    def generate(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> list[GeneratedQuestion]:
        self._validate_context(request, context)
        self._validate_requested_types(request)

        generated_questions = self.provider.generate_questions(request, context)
        if len(generated_questions) != request.question_count:
            raise ValueError(
                "Generation provider returned an unexpected number of questions."
            )

        return [
            self._validate_generated_question(question, request, context)
            for question in generated_questions
        ]

    @staticmethod
    def _validate_context(request: GenerationRequest, context: ContextPackage) -> None:
        if not context.selected_chunk_ids or not context.context_text.strip():
            raise ValueError("Generation requires a non-empty grounded context package.")
        if context.course_id != request.course_id:
            raise ValueError("Context course scope must match the generation request.")
        if request.module_id is not None and context.module_id != request.module_id:
            raise ValueError("Context module scope must match the generation request.")
        if request.lesson_id is not None and context.lesson_id != request.lesson_id:
            raise ValueError("Context lesson scope must match the generation request.")

    @staticmethod
    def _validate_requested_types(request: GenerationRequest) -> None:
        unsupported_types = [
            question_type
            for question_type in request.question_types
            if question_type not in _SUPPORTED_QUESTION_TYPES
        ]
        if unsupported_types:
            unsupported = ", ".join(question_type.value for question_type in unsupported_types)
            raise ValueError(f"Unsupported question types requested: {unsupported}.")

    @staticmethod
    def _validate_generated_question(
        question: GeneratedQuestion,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> GeneratedQuestion:
        validated_question = GeneratedQuestion.model_validate(question.model_dump(mode="python"))

        if validated_question.question_type not in request.question_types:
            raise ValueError("Generated question type was not requested.")
        if not set(validated_question.source_chunk_ids).issubset(set(context.selected_chunk_ids)):
            raise ValueError("Generated question referenced chunk IDs outside the current context.")
        if validated_question.course_id != request.course_id:
            raise ValueError("Generated question course scope must match the request.")
        if validated_question.module_id != request.module_id:
            raise ValueError("Generated question module scope must match the request.")
        if validated_question.lesson_id != request.lesson_id:
            raise ValueError("Generated question lesson scope must match the request.")
        return validated_question
