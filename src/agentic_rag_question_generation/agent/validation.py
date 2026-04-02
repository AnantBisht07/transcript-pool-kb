"""Validation agent orchestration."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    ValidationDecision,
)
from ..validation.service import ValidationService


@dataclass(slots=True)
class ValidationAgent:
    """Runs grounding and quality validation before persistence."""

    service: ValidationService

    def validate(
        self,
        request: GenerationRequest,
        questions: Sequence[GeneratedQuestion],
        context: ContextPackage,
    ) -> Sequence[ValidationDecision]:
        return self.service.validate(request, questions, context)
