"""Retrieval-layer models for evidence selection and critique outputs."""

from __future__ import annotations

from dataclasses import dataclass, field

from ..core.contracts import TranscriptChunk
from ..core.enums import ContextCritiqueDecision


@dataclass(slots=True)
class EvidenceCandidateSet:
    """Captured retrieval state for a single evidence-gathering pass."""

    retrieval_query: str
    applied_filters: dict[str, object] = field(default_factory=dict)
    retrieved_chunks: list[TranscriptChunk] = field(default_factory=list)
    reranked_chunks: list[TranscriptChunk] = field(default_factory=list)
    retrieval_limit: int = 0


@dataclass(slots=True)
class ContextCritiqueResult:
    """Actionable output from the context critic."""

    decision: ContextCritiqueDecision
    notes: list[str] = field(default_factory=list)
    recommended_query: str | None = None
    recommended_filters: dict[str, object | None] = field(default_factory=dict)
