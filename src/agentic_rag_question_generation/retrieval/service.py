"""Retrieval workflow coordination."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..core.contracts import ContextPackage, GenerationRequest
from ..core.enums import ContextCritiqueDecision
from ..core.settings import Settings, get_settings
from .models import ContextCritiqueResult, EvidenceCandidateSet
from .tools import ContextBuilder, RerankTool, RetrievalTool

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


def _normalize_query(query: str) -> str:
    tokens = re.findall(r"[a-z0-9]+", query.lower())
    return " ".join(tokens)


def _derive_query_from_request(request: GenerationRequest) -> str:
    parts = [
        request.lesson_id or request.module_id or request.course_id,
        *(question_type.value.replace("_", " ") for question_type in request.question_types),
        request.difficulty.value,
        "key concepts definitions examples",
    ]
    return _normalize_query(" ".join(part for part in parts if part))


@dataclass(slots=True)
class RetrievalService:
    """Coordinates retrieval, reranking, and context building."""

    retrieval_tool: RetrievalTool
    rerank_tool: RerankTool
    context_builder: ContextBuilder
    settings: Settings = field(default_factory=get_settings)

    def build_retrieval_query(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
    ) -> str:
        if critique_result is not None and critique_result.recommended_query:
            query = critique_result.recommended_query
        elif query_override:
            query = query_override
        else:
            query = _derive_query_from_request(request)

        normalized_query = _normalize_query(query)
        if normalized_query:
            return normalized_query
        return _derive_query_from_request(request)

    def build_filters(
        self,
        request: GenerationRequest,
        *,
        critique_result: ContextCritiqueResult | None = None,
    ) -> dict[str, object]:
        filters: dict[str, object] = {"course_id": request.course_id}
        if request.module_id is not None:
            filters["module_id"] = request.module_id
        if request.lesson_id is not None:
            filters["lesson_id"] = request.lesson_id

        if critique_result is None:
            return filters

        for key, value in critique_result.recommended_filters.items():
            if value is None:
                filters.pop(key, None)
            else:
                filters[key] = value
        return filters

    def retrieve_candidates(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
        limit: int | None = None,
    ) -> EvidenceCandidateSet:
        retrieval_query = self.build_retrieval_query(
            request,
            query_override=query_override,
            critique_result=critique_result,
        )
        filters = self.build_filters(request, critique_result=critique_result)
        retrieval_limit = limit or self.settings.retrieval_candidate_limit

        retrieved_chunks = self.retrieval_tool.retrieve(
            retrieval_query,
            filters=filters,
            limit=retrieval_limit,
        )
        reranked_chunks = self.rerank_tool.rerank(retrieval_query, retrieved_chunks)

        return EvidenceCandidateSet(
            retrieval_query=retrieval_query,
            applied_filters=filters,
            retrieved_chunks=list(retrieved_chunks),
            reranked_chunks=list(reranked_chunks[:retrieval_limit]),
            retrieval_limit=retrieval_limit,
        )

    def build_context(
        self,
        request: GenerationRequest,
        *,
        query_override: str | None = None,
        critique_result: ContextCritiqueResult | None = None,
        limit: int | None = None,
    ) -> ContextPackage:
        evidence = self.retrieve_candidates(
            request,
            query_override=query_override,
            critique_result=critique_result,
            limit=limit,
        )
        return self.context_builder.build(
            course_id=request.course_id,
            module_id=request.module_id,
            lesson_id=request.lesson_id,
            query=evidence.retrieval_query,
            chunks=evidence.reranked_chunks,
        )

    @staticmethod
    def apply_critique_retry(
        critique_result: ContextCritiqueResult,
    ) -> ContextCritiqueDecision:
        return critique_result.decision
