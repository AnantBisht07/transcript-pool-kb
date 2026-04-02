"""Context critique agent."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..core.contracts import ContextPackage
from ..core.enums import ContextCritiqueDecision
from ..core.settings import Settings, get_settings
from ..retrieval.models import ContextCritiqueResult

_GENERIC_QUERY_TERMS = {
    "answer",
    "course",
    "easy",
    "evidence",
    "from",
    "generate",
    "grounded",
    "hard",
    "lesson",
    "mcq",
    "medium",
    "module",
    "question",
    "questions",
    "short",
    "true",
    "false",
}


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _significant_query_terms(text: str) -> list[str]:
    return [token for token in _tokenize(text) if token not in _GENERIC_QUERY_TERMS]


def _sentence_units(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []
    return [
        unit.strip()
        for unit in re.split(r"(?<=[.!?])\s+|\n+", normalized)
        if unit.strip()
    ]


def _redundancy_ratio(units: Iterable[str]) -> float:
    unit_list = [unit for unit in units if unit]
    if not unit_list:
        return 0.0
    normalized_units = {" ".join(unit.split()).lower() for unit in unit_list}
    return 1.0 - (len(normalized_units) / len(unit_list))


def _rewrite_query(context: ContextPackage) -> str:
    candidates = _significant_query_terms(context.retrieval_query)
    if not candidates:
        candidates = [
            token
            for token in _tokenize(context.context_text)
            if token not in _GENERIC_QUERY_TERMS and len(token) > 2
        ]
    deduped = list(dict.fromkeys(candidates))
    if deduped:
        return " ".join(deduped[:8])

    fallback_parts = [
        context.lesson_id,
        context.module_id,
        context.course_id,
        "key concepts examples",
    ]
    return " ".join(part for part in fallback_parts if part)


@dataclass(slots=True)
class ContextCritic:
    """Decides whether retrieved evidence is sufficient for grounded generation."""

    settings: Settings = field(default_factory=get_settings)

    def critique(self, context: ContextPackage) -> ContextCritiqueResult:
        token_count = context.token_count or len(context.context_text.split())
        selected_chunk_count = len(list(dict.fromkeys(context.selected_chunk_ids)))
        redundancy = _redundancy_ratio(_sentence_units(context.context_text))
        significant_query_terms = _significant_query_terms(context.retrieval_query)

        if not significant_query_terms:
            return ContextCritiqueResult(
                decision=ContextCritiqueDecision.NEEDS_QUERY_REWRITE,
                notes=["Retrieval query is too generic to target grounded evidence reliably."],
                recommended_query=_rewrite_query(context),
            )

        if (
            selected_chunk_count < self.settings.context_min_chunk_count
            or token_count < self.settings.context_min_token_count
        ):
            recommended_filters = {"course_id": context.course_id}
            if context.lesson_id is not None:
                recommended_filters["lesson_id"] = None
            elif context.module_id is not None:
                recommended_filters["module_id"] = None
            return ContextCritiqueResult(
                decision=ContextCritiqueDecision.NEEDS_BROADER_RETRIEVAL,
                notes=["Retrieved evidence is too thin for grounded generation."],
                recommended_query=context.retrieval_query or _rewrite_query(context),
                recommended_filters=recommended_filters,
            )

        if (
            token_count
            >= int(
                self.settings.context_token_budget
                * self.settings.context_narrowing_budget_ratio
            )
            and selected_chunk_count > self.settings.context_min_chunk_count
        ):
            recommended_filters = {"course_id": context.course_id}
            if context.lesson_id is not None:
                recommended_filters["lesson_id"] = context.lesson_id
            elif context.module_id is not None:
                recommended_filters["module_id"] = context.module_id
            return ContextCritiqueResult(
                decision=ContextCritiqueDecision.NEEDS_NARROWER_RETRIEVAL,
                notes=["Retrieved evidence is near the token budget and likely too diffuse."],
                recommended_filters=recommended_filters,
            )

        if redundancy > self.settings.context_max_redundancy_ratio:
            return ContextCritiqueResult(
                decision=ContextCritiqueDecision.NEEDS_QUERY_REWRITE,
                notes=["Retrieved evidence is overly redundant and needs a sharper query."],
                recommended_query=_rewrite_query(context),
            )

        return ContextCritiqueResult(
            decision=ContextCritiqueDecision.SUFFICIENT,
            notes=["Retrieved evidence is sufficient for grounded generation."],
        )

    def assess(self, context: ContextPackage) -> ContextCritiqueDecision:
        return self.critique(context).decision
