"""Generation agent orchestration."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..core.contracts import ContextPackage, GeneratedQuestion, GenerationRequest
from ..generation.service import GenerationService


@dataclass(slots=True)
class GenerationAgent:
    """Generates structured question objects from approved context."""

    service: GenerationService

    def generate(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> Sequence[GeneratedQuestion]:
        return self.service.generate(request, context)
