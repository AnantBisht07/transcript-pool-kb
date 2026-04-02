"""Retrieval agent orchestration."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.contracts import ContextPackage, GenerationRequest
from ..retrieval.models import ContextCritiqueResult, EvidenceCandidateSet
from ..retrieval.service import RetrievalService


@dataclass(slots=True)
class RetrievalAgent:
    """Retrieves, reranks, and packages evidence for downstream generation."""

    service: RetrievalService

    def retrieve_candidates(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
        limit: int | None = None,
    ) -> EvidenceCandidateSet:
        return self.service.retrieve_candidates(
            request,
            query_override=query_override,
            critique_result=critique_result,
            limit=limit,
        )

    def retrieve(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
        limit: int | None = None,
    ) -> ContextPackage:
        return self.service.build_context(
            request,
            query_override=query_override,
            critique_result=critique_result,
            limit=limit,
        )
