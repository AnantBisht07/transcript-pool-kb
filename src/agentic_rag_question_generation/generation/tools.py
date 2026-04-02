"""Output tool placeholders."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from ..core.contracts import GeneratedQuestion
from ..core.interfaces import ExportFormatter


@dataclass(slots=True)
class ExportTool:
    """Formats approved questions for API, JSON, or CSV delivery."""

    formatter: ExportFormatter

    def export_json(self, questions: Sequence[GeneratedQuestion]) -> str:
        return self.formatter.to_json(questions)

    def export_csv(self, questions: Sequence[GeneratedQuestion]) -> str:
        return self.formatter.to_csv(questions)
