"""Mock-friendly adapter placeholders for external integrations."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from io import StringIO
from typing import Any
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models
from qdrant_client.http.exceptions import ResponseHandlingException

from ..core.constants import (
    DEFAULT_QDRANT_COLLECTION_NAME,
    DEFAULT_QDRANT_URL,
    IN_MEMORY_QDRANT_LOCATION,
)
from ..core.contracts import (
    ContextPackage,
    GeneratedQuestion,
    GenerationRequest,
    TranscriptChunk,
)
from ..core.enums import QuestionType
from ..core.interfaces import (
    DuplicateDetectionProvider,
    EmbeddingProvider,
    ExportFormatter,
    GenerationProvider,
    RerankerProvider,
    VectorStoreAdapter,
)


def _normalize_vector(vector: list[float]) -> list[float]:
    magnitude = math.sqrt(sum(component * component for component in vector))
    if magnitude == 0:
        return vector
    return [component / magnitude for component in vector]


def _build_mock_embedding(text: str, dimension: int) -> list[float]:
    vector: list[float] = []
    counter = 0
    while len(vector) < dimension:
        digest = hashlib.sha256(f"{counter}:{text}".encode()).digest()
        for offset in range(0, len(digest), 4):
            chunk = digest[offset : offset + 4]
            raw_value = int.from_bytes(chunk, byteorder="big", signed=False)
            vector.append((raw_value / 2**32) * 2.0 - 1.0)
            if len(vector) == dimension:
                break
        counter += 1
    return _normalize_vector(vector)


def _tokenize_text(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _normalized_phrase(text: str) -> str:
    return " ".join(_tokenize_text(text))


def _split_sentences(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", normalized)
        if sentence.strip()
    ]


def _extract_context_facts(context: ContextPackage) -> list[tuple[str, str]]:
    sections = re.findall(
        r"\[(?P<chunk_id>[^\]]+)\]\s*(?P<content>.*?)(?=\n\s*\n\[|$)",
        context.context_text,
        flags=re.DOTALL,
    )
    facts: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for chunk_id, content in sections:
        for sentence in _split_sentences(content):
            key = (chunk_id.strip(), _normalized_phrase(sentence))
            if key[1] and key not in seen:
                seen.add(key)
                facts.append((chunk_id.strip(), sentence.strip()))
    if facts:
        return facts

    fallback_chunk_id = context.selected_chunk_ids[0] if context.selected_chunk_ids else "context"
    for sentence in _split_sentences(context.context_text):
        normalized = _normalized_phrase(sentence)
        if normalized:
            facts.append((fallback_chunk_id, sentence.strip()))
    return facts


def _build_mcq_options(
    correct_fact: str,
    supporting_facts: Sequence[str],
) -> list[str]:
    options = [correct_fact]
    for fact in supporting_facts:
        if fact != correct_fact and fact not in options:
            options.append(fact)
        if len(options) == 4:
            break
    while len(options) < 3:
        options.append(f"Distractor option {len(options)}.")
    return options


@dataclass(slots=True)
class MockEmbeddingAdapter(EmbeddingProvider):
    """Deterministic local embedding stub."""

    dimension: int = 8

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        return [_build_mock_embedding(text, self.dimension) for text in texts]


@dataclass(slots=True)
class MockRerankAdapter(RerankerProvider):
    """Deterministic local reranker stub."""

    def rerank(self, query: str, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        query_terms = set(_tokenize_text(query))
        if not query_terms:
            return list(chunks)
        return sorted(
            chunks,
            key=lambda chunk: (
                -len(query_terms.intersection(_tokenize_text(chunk.text))),
                chunk.position,
                chunk.chunk_id,
            ),
        )


@dataclass(slots=True)
class MockGenerationAdapter(GenerationProvider):
    """Deterministic local generation stub."""

    def generate_questions(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> list[GeneratedQuestion]:
        facts = _extract_context_facts(context)
        if not facts:
            return []

        generated_questions: list[GeneratedQuestion] = []
        question_types = list(request.question_types)
        fact_texts = [fact for _, fact in facts]

        for index in range(request.question_count):
            chunk_id, fact = facts[index % len(facts)]
            question_type = question_types[index % len(question_types)]
            fact_without_terminal = fact.rstrip(".?!")
            if question_type is QuestionType.MCQ:
                generated_questions.append(
                    GeneratedQuestion(
                        question_type=QuestionType.MCQ,
                        question=f"Which statement is supported by the evidence from {chunk_id}?",
                        options=_build_mcq_options(fact, fact_texts),
                        answer=fact,
                        explanation=f"The context explicitly states: {fact_without_terminal}.",
                        difficulty=request.difficulty,
                        source_chunk_ids=[chunk_id],
                        course_id=request.course_id,
                        module_id=request.module_id,
                        lesson_id=request.lesson_id,
                    )
                )
                continue

            if question_type is QuestionType.SHORT_ANSWER:
                topic_terms = _tokenize_text(fact_without_terminal)[:3]
                topic = " ".join(topic_terms) if topic_terms else "the lesson evidence"
                generated_questions.append(
                    GeneratedQuestion(
                        question_type=QuestionType.SHORT_ANSWER,
                        question=(
                            "According to the evidence, what should a learner know "
                            f"about {topic}?"
                        ),
                        options=[],
                        answer=fact_without_terminal,
                        explanation=(
                            f"This answer is grounded in {chunk_id}: "
                            f"{fact_without_terminal}."
                        ),
                        difficulty=request.difficulty,
                        source_chunk_ids=[chunk_id],
                        course_id=request.course_id,
                        module_id=request.module_id,
                        lesson_id=request.lesson_id,
                    )
                )
                continue

            raise ValueError(f"Unsupported mock question type '{question_type.value}'.")

        return generated_questions


@dataclass(slots=True)
class InMemoryDuplicateDetectionAdapter(DuplicateDetectionProvider):
    """Simple local duplicate detector placeholder."""

    similarity_threshold: float = 0.85

    def find_duplicates(self, questions: Sequence[GeneratedQuestion]) -> list[str]:
        duplicates: list[str] = []
        seen_questions: list[tuple[GeneratedQuestion, set[str]]] = []
        for question in questions:
            current_terms = set(_tokenize_text(question.question))
            for existing_question, existing_terms in seen_questions:
                similarity = _jaccard_similarity(current_terms, existing_terms)
                if (
                    _normalized_phrase(question.question)
                    == _normalized_phrase(existing_question.question)
                    or similarity >= self.similarity_threshold
                ):
                    duplicates.append(str(question.question_id))
                    break
            else:
                seen_questions.append((question, current_terms))
        return duplicates


@dataclass(slots=True)
class JsonCsvExportAdapter(ExportFormatter):
    """Minimal formatter for local development and testing."""

    def to_json(self, questions: Sequence[GeneratedQuestion]) -> str:
        return json.dumps([question.model_dump(mode="json") for question in questions], indent=2)

    def to_csv(self, questions: Sequence[GeneratedQuestion]) -> str:
        output = StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=[
                "question_id",
                "question_type",
                "question",
                "answer",
                "difficulty",
                "status",
            ],
        )
        writer.writeheader()
        for question in questions:
            writer.writerow(
                {
                    "question_id": question.question_id,
                    "question_type": question.question_type,
                    "question": question.question,
                    "answer": question.answer,
                    "difficulty": question.difficulty,
                    "status": question.status,
                }
            )
        return output.getvalue()


@dataclass(slots=True)
class QdrantAdapter(VectorStoreAdapter):
    """Qdrant-backed vector-store adapter."""

    collection_name: str = DEFAULT_QDRANT_COLLECTION_NAME
    url: str = DEFAULT_QDRANT_URL
    client: QdrantClient | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.client is None:
            if self.url == IN_MEMORY_QDRANT_LOCATION:
                self.client = QdrantClient(location=IN_MEMORY_QDRANT_LOCATION)
            else:
                self.client = QdrantClient(url=self.url)

    def upsert_chunks(
        self,
        chunks: Sequence[TranscriptChunk],
        embeddings: Sequence[Sequence[float]],
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("Chunks and embeddings must have the same length.")
        if not chunks:
            return
        vector_size = len(embeddings[0])
        if vector_size == 0:
            raise ValueError("Embeddings must not be empty.")
        if any(len(embedding) != vector_size for embedding in embeddings):
            raise ValueError("Embeddings must all use the same vector size.")

        self._ensure_collection(vector_size)

        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                qdrant_models.PointStruct(
                    id=str(uuid5(NAMESPACE_URL, chunk.chunk_id)),
                    vector=[float(component) for component in embedding],
                    payload=self._chunk_to_payload(chunk),
                )
                for chunk, embedding in zip(chunks, embeddings, strict=True)
            ],
            wait=True,
        )

    def query_by_vector(
        self,
        query_vector: Sequence[float],
        *,
        filters: Mapping[str, object] | None = None,
        limit: int = 10,
    ) -> list[TranscriptChunk]:
        if limit < 1 or not query_vector:
            return []
        if not self.client.collection_exists(self.collection_name):
            return []

        normalized_query_vector = [float(component) for component in query_vector]
        query_filter = self._build_filter(filters)

        if self._supports_http_search():
            response = self.client._client.http.search_api.search_points(
                collection_name=self.collection_name,
                search_request=qdrant_models.SearchRequest(
                    vector=normalized_query_vector,
                    filter=query_filter,
                    limit=limit,
                    with_payload=True,
                    with_vector=False,
                ),
            )
            points = response.result or []
        else:
            try:
                response = self.client.query_points(
                    collection_name=self.collection_name,
                    query=normalized_query_vector,
                    query_filter=query_filter,
                    limit=limit,
                    with_payload=True,
                    with_vectors=False,
                )
            except ResponseHandlingException:
                response = self.client._client.http.search_api.search_points(
                    collection_name=self.collection_name,
                    search_request=qdrant_models.SearchRequest(
                        vector=normalized_query_vector,
                        filter=query_filter,
                        limit=limit,
                        with_payload=True,
                        with_vector=False,
                    ),
                )
                points = response.result or []
            else:
                points = response.points

        return [
            self._payload_to_chunk(point.payload)
            for point in points
            if point.payload is not None
        ]

    def _ensure_collection(self, vector_size: int) -> None:
        if self.client.collection_exists(self.collection_name):
            return
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config=qdrant_models.VectorParams(
                size=vector_size,
                distance=qdrant_models.Distance.COSINE,
            ),
        )

    def _supports_http_search(self) -> bool:
        return hasattr(self.client, "_client") and hasattr(self.client._client, "http")

    @staticmethod
    def _build_filter(filters: Mapping[str, object] | None) -> qdrant_models.Filter | None:
        if not filters:
            return None
        conditions = [
            qdrant_models.FieldCondition(
                key=key,
                match=qdrant_models.MatchValue(value=value),
            )
            for key, value in filters.items()
            if value is not None
        ]
        if not conditions:
            return None
        return qdrant_models.Filter(must=conditions)

    @staticmethod
    def _chunk_to_payload(chunk: TranscriptChunk) -> dict[str, Any]:
        return {
            "course_id": chunk.course_id,
            "module_id": chunk.module_id,
            "lesson_id": chunk.lesson_id,
            "chunk_id": chunk.chunk_id,
            "document_id": chunk.document_id,
            "source_type": chunk.source_type.value,
            "text": chunk.text,
            "position": chunk.position,
            "language": chunk.language,
            "speaker": chunk.speaker,
            "start_timestamp": chunk.start_timestamp,
            "end_timestamp": chunk.end_timestamp,
            "metadata": dict(chunk.metadata),
        }

    @staticmethod
    def _payload_to_chunk(payload: Mapping[str, Any]) -> TranscriptChunk:
        return TranscriptChunk(
            chunk_id=str(payload["chunk_id"]),
            document_id=str(payload["document_id"]),
            course_id=str(payload["course_id"]),
            module_id=payload.get("module_id"),
            lesson_id=payload.get("lesson_id"),
            source_type=str(payload.get("source_type", "txt")),
            text=str(payload["text"]),
            position=int(payload.get("position", 0)),
            language=payload.get("language"),
            speaker=payload.get("speaker"),
            start_timestamp=payload.get("start_timestamp"),
            end_timestamp=payload.get("end_timestamp"),
            metadata=dict(payload.get("metadata") or {}),
        )


@dataclass(slots=True)
class BGEEmbeddingAdapter(EmbeddingProvider):
    """Production embedding adapter scaffold."""

    endpoint_url: str
    model_name: str = "bge-m3"
    timeout_seconds: float = 30.0

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        raise NotImplementedError("Wire the BGE embedding service in a later phase.")


@dataclass(slots=True)
class BGERerankAdapter(RerankerProvider):
    """Production rerank adapter scaffold."""

    endpoint_url: str
    model_name: str = "bge-reranker"
    timeout_seconds: float = 30.0

    def rerank(self, query: str, chunks: Sequence[TranscriptChunk]) -> list[TranscriptChunk]:
        if not chunks:
            return []
        raise NotImplementedError("Wire the BGE reranker service in a later phase.")


@dataclass(slots=True)
class VLLMGenerationAdapter(GenerationProvider):
    """Production generation adapter scaffold."""

    endpoint_url: str
    model_name: str
    timeout_seconds: float = 30.0

    def generate_questions(
        self,
        request: GenerationRequest,
        context: ContextPackage,
    ) -> list[GeneratedQuestion]:
        raise NotImplementedError("Wire the vLLM generation service in a later phase.")


def _jaccard_similarity(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)
