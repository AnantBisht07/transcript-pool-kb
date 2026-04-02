"""Retrieval tool placeholders."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ..core.contracts import ContextPackage, TranscriptChunk
from ..core.interfaces import EmbeddingProvider, RerankerProvider, VectorStoreAdapter


def _estimate_token_count(text: str) -> int:
    return len(text.split())


def _normalize_text_fragment(text: str) -> str:
    return " ".join(text.split()).strip().lower()


def _split_text_units(text: str) -> list[str]:
    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized_text:
        return []
    paragraph_units = [unit.strip() for unit in normalized_text.split("\n\n") if unit.strip()]
    units: list[str] = []
    for paragraph in paragraph_units or [normalized_text]:
        sentence_units = [
            unit.strip()
            for unit in re.split(r"(?<=[.!?])\s+", paragraph)
            if unit.strip()
        ]
        units.extend(sentence_units or [paragraph])
    return units


def _truncate_to_token_budget(text: str, token_budget: int) -> str:
    if token_budget < 1:
        return ""
    tokens = text.split()
    return " ".join(tokens[:token_budget]).strip()


@dataclass(slots=True)
class EmbeddingTool:
    """Creates embeddings through a pluggable provider interface."""

    provider: EmbeddingProvider

    def embed_query(self, query: str) -> list[float]:
        embeddings = self.provider.embed_texts([query])
        if not embeddings:
            raise ValueError("Embedding provider returned no query embedding.")
        return embeddings[0]

    def embed_chunks(self, chunks: Sequence[TranscriptChunk]) -> list[list[float]]:
        if not chunks:
            return []
        return self.provider.embed_texts([chunk.text for chunk in chunks])


@dataclass(slots=True)
class RetrievalTool:
    """Queries the vector store for candidate evidence."""

    vector_store: VectorStoreAdapter
    embedding_tool: EmbeddingTool | None = None

    def query_by_vector(
        self,
        query_vector: Sequence[float],
        *,
        filters: Mapping[str, object] | None = None,
        limit: int = 10,
    ) -> list[TranscriptChunk]:
        return self.vector_store.query_by_vector(query_vector, filters=filters, limit=limit)

    def retrieve(
        self,
        query: str,
        *,
        filters: Mapping[str, object] | None = None,
        limit: int = 10,
    ) -> list[TranscriptChunk]:
        if self.embedding_tool is None:
            raise ValueError("RetrievalTool.retrieve requires an embedding tool.")
        query_vector = self.embedding_tool.embed_query(query)
        return self.query_by_vector(query_vector, filters=filters, limit=limit)


@dataclass(slots=True)
class RerankTool:
    """Reorders candidate chunks with a dedicated reranking provider."""

    provider: RerankerProvider

    def rerank(self, query: str, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        return self.provider.rerank(query, chunks)


@dataclass(slots=True)
class ContextBuilder:
    """Builds prompt-ready context packages from retrieved chunks."""

    token_budget: int

    def build(
        self,
        *,
        course_id: str,
        query: str,
        chunks: Sequence[TranscriptChunk],
        module_id: str | None = None,
        lesson_id: str | None = None,
    ) -> ContextPackage:
        seen_units: set[str] = set()
        included_chunk_ids: list[str] = []
        merged_sections: list[str] = []
        coverage_notes: list[str] = []
        token_count = 0

        for chunk in chunks:
            unique_units = [
                unit
                for unit in _split_text_units(chunk.text)
                if _normalize_text_fragment(unit) not in seen_units
            ]
            if not unique_units:
                coverage_notes.append(f"Skipped redundant content from chunk '{chunk.chunk_id}'.")
                continue

            for unit in unique_units:
                seen_units.add(_normalize_text_fragment(unit))

            chunk_text = " ".join(unique_units).strip()
            chunk_tokens = _estimate_token_count(chunk_text)
            remaining_budget = self.token_budget - token_count

            if remaining_budget < 1:
                coverage_notes.append("Context token budget reached before all chunks were merged.")
                break

            if chunk_tokens > remaining_budget:
                truncated_chunk = _truncate_to_token_budget(chunk_text, remaining_budget)
                if truncated_chunk:
                    merged_sections.append(f"[{chunk.chunk_id}] {truncated_chunk}")
                    included_chunk_ids.append(chunk.chunk_id)
                    token_count += _estimate_token_count(truncated_chunk)
                coverage_notes.append("Context was truncated to the configured token budget.")
                break

            merged_sections.append(f"[{chunk.chunk_id}] {chunk_text}")
            included_chunk_ids.append(chunk.chunk_id)
            token_count += chunk_tokens

        return ContextPackage(
            course_id=course_id,
            module_id=module_id,
            lesson_id=lesson_id,
            retrieval_query=query,
            selected_chunk_ids=included_chunk_ids,
            context_text="\n\n".join(merged_sections),
            token_count=token_count,
            coverage_notes=coverage_notes,
        )
