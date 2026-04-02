"""Validation workflow coordination."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field

from ..core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    ValidationDecision,
)
from ..core.enums import ValidationAction
from ..core.interfaces import DifficultyVerifier
from ..core.settings import Settings, get_settings
from .tools import DefaultDifficultyVerifier, DuplicateDetectionTool

_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "with",
}


def _significant_terms(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+", text.lower())
        if token not in _STOP_WORDS and len(token) > 2
    }


@dataclass(slots=True)
class ValidationService:
    """Coordinates deterministic and model-assisted validation checks."""

    duplicate_detection_tool: DuplicateDetectionTool
    settings: Settings = field(default_factory=get_settings)
    difficulty_verifier: DifficultyVerifier = field(default_factory=DefaultDifficultyVerifier)

    def validate(
        self,
        request: GenerationRequest,
        questions: Sequence[GeneratedQuestion],
        context: ContextPackage,
    ) -> list[ValidationDecision]:
        duplicate_ids = self.duplicate_detection_tool.detect_duplicates(questions)
        context_terms = _significant_terms(context.context_text)
        context_chunk_ids = set(context.selected_chunk_ids)

        return [
            self._validate_question(
                request=request,
                question=question,
                context=context,
                context_terms=context_terms,
                context_chunk_ids=context_chunk_ids,
                duplicate_ids=duplicate_ids,
            )
            for question in questions
        ]

    def _validate_question(
        self,
        *,
        request: GenerationRequest,
        question: GeneratedQuestion,
        context: ContextPackage,
        context_terms: set[str],
        context_chunk_ids: set[str],
        duplicate_ids: set[str],
    ) -> ValidationDecision:
        source_ids_valid = bool(question.source_chunk_ids) and set(
            question.source_chunk_ids
        ).issubset(context_chunk_ids)
        grounding_overlap = len(
            _significant_terms(question.answer).intersection(context_terms)
        )
        explanation_overlap = len(
            _significant_terms(question.explanation).intersection(context_terms)
        )
        grounded = (
            source_ids_valid
            and grounding_overlap >= self.settings.validation_grounding_min_overlap
            and explanation_overlap >= 1
        )
        duplicate = str(question.question_id) in duplicate_ids
        difficulty_match = self.difficulty_verifier.matches(
            question,
            request.difficulty,
            context,
        )

        quality_score = self._quality_score(
            question=question,
            grounded=grounded,
            duplicate=duplicate,
            difficulty_match=difficulty_match,
        )
        decision, notes = self._decide(
            grounded=grounded,
            duplicate=duplicate,
            difficulty_match=difficulty_match,
            quality_score=quality_score,
            source_ids_valid=source_ids_valid,
        )

        return ValidationDecision(
            question_id=question.question_id,
            grounded=grounded,
            duplicate=duplicate,
            difficulty_match=difficulty_match,
            quality_score=quality_score,
            decision=decision,
            notes=notes,
        )

    def _quality_score(
        self,
        *,
        question: GeneratedQuestion,
        grounded: bool,
        duplicate: bool,
        difficulty_match: bool,
    ) -> float:
        score = 0.0
        if grounded:
            score += 0.25
        if not duplicate:
            score += 0.15
        if difficulty_match:
            score += 0.15
        if len(question.question.split()) >= 6:
            score += 0.15
        if len(question.answer.split()) >= 5:
            score += 0.15
        if len(question.explanation.split()) >= 8:
            score += 0.15
        return round(min(score, 1.0), 2)

    def _decide(
        self,
        *,
        grounded: bool,
        duplicate: bool,
        difficulty_match: bool,
        quality_score: float,
        source_ids_valid: bool,
    ) -> tuple[ValidationAction, list[str]]:
        notes: list[str] = []

        if duplicate:
            notes.append("Question is a duplicate or near-duplicate of another generated item.")
            return ValidationAction.DISCARD, notes

        if not grounded:
            if not source_ids_valid:
                notes.append("Question references chunk IDs outside the retrieved context.")
            else:
                notes.append(
                    "Question answer or explanation is not sufficiently grounded in context."
                )
            return ValidationAction.RETRY_RETRIEVAL, notes

        if not difficulty_match:
            notes.append("Question difficulty does not match the requested difficulty.")
            return ValidationAction.REPAIR_GENERATION, notes

        if quality_score >= self.settings.validation_approve_score_threshold:
            notes.append("Question passed grounding, difficulty, and quality checks.")
            return ValidationAction.APPROVE, notes

        if quality_score >= self.settings.validation_repair_score_threshold:
            notes.append(
                "Question is grounded but needs targeted repair for clarity or completeness."
            )
            return ValidationAction.REPAIR_GENERATION, notes

        if quality_score >= self.settings.validation_retry_generation_score_threshold:
            notes.append("Question is grounded but too weak to approve without regeneration.")
            return ValidationAction.RETRY_GENERATION, notes

        notes.append("Question quality is too low to keep in the current batch.")
        return ValidationAction.DISCARD, notes
