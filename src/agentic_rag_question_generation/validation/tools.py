"""Validation tools."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..core.contracts import ContextPackage, GeneratedQuestion
from ..core.enums import DifficultyLevel
from ..core.interfaces import DifficultyVerifier, DuplicateDetectionProvider


@dataclass(slots=True)
class DuplicateDetectionTool:
    """Checks for duplicate or near-duplicate generated questions."""

    provider: DuplicateDetectionProvider

    def detect_duplicates(self, questions: Sequence[GeneratedQuestion]) -> set[str]:
        return set(self.provider.find_duplicates(questions))


@dataclass(slots=True)
class DefaultDifficultyVerifier(DifficultyVerifier):
    """Deterministic fallback difficulty verification."""

    def matches(
        self,
        question: GeneratedQuestion,
        requested_difficulty: DifficultyLevel,
        context: ContextPackage,
    ) -> bool:
        del context
        return question.difficulty is requested_difficulty
