from __future__ import annotations

from dataclasses import dataclass, field

from agentic_rag_question_generation.core.enums import SourceContentType
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.ingestion.chunking import LessonAwareChunker
from agentic_rag_question_generation.ingestion.loaders import SrtDocumentLoader, TextDocumentLoader
from agentic_rag_question_generation.ingestion.models import IndexingRequest
from agentic_rag_question_generation.ingestion.service import IngestionService


@dataclass(slots=True)
class RecordingDocumentRepository:
    calls: list[dict[str, object]] = field(default_factory=list)

    def add_document(self, **kwargs) -> dict[str, object]:
        self.calls.append(dict(kwargs))
        return dict(kwargs)


@dataclass(slots=True)
class RecordingTranscriptRepository:
    chunks: list[object] = field(default_factory=list)

    def add_chunks(self, chunks):
        stored_chunks = list(chunks)
        self.chunks.extend(stored_chunks)
        return stored_chunks


def test_txt_loader_parses_plain_text(tmp_path) -> None:
    source_path = tmp_path / "lesson_notes.txt"
    source_path.write_text("Lesson 1: Trees\n\nBinary trees are useful.\n", encoding="utf-8")

    request = IndexingRequest(
        source_path=source_path,
        course_id="course-123",
        module_id="module-1",
        document_id="doc-txt",
        language="en",
    )

    document = TextDocumentLoader().load(request)

    assert document.document_id == "doc-txt"
    assert document.source_type is SourceContentType.TXT
    assert len(document.segments) == 1
    assert document.segments[0].text.startswith("Lesson 1: Trees")


def test_srt_loader_parses_timestamps_and_speaker(tmp_path) -> None:
    source_path = tmp_path / "captions.srt"
    source_path.write_text(
        "\n".join(
            [
                "1",
                "00:00:01,000 --> 00:00:04,000",
                "Instructor: Balanced trees stay shallow.",
                "",
                "2",
                "00:00:05,500 --> 00:00:07,000",
                "Instructor: They keep lookup time predictable.",
            ]
        ),
        encoding="utf-8",
    )

    request = IndexingRequest(source_path=source_path, course_id="course-123", language="en")
    document = SrtDocumentLoader().load(request)

    assert document.source_type is SourceContentType.SRT
    assert len(document.segments) == 2
    assert document.segments[0].speaker == "Instructor"
    assert document.segments[0].text == "Balanced trees stay shallow."
    assert document.segments[0].start_timestamp == 1.0
    assert document.segments[0].end_timestamp == 4.0
    assert document.segments[1].start_timestamp == 5.5
    assert document.segments[1].end_timestamp == 7.0


def test_ingestion_service_outputs_normalized_chunks(tmp_path) -> None:
    source_path = tmp_path / "messy_notes.txt"
    source_path.write_text(
        "Lesson 1: Trees\n\n  Binary   trees are useful. \r\n\r\n They support   fast lookup. \n",
        encoding="utf-8",
    )

    service = IngestionService(
        settings=Settings(),
        chunker=LessonAwareChunker(max_characters=120),
    )
    result = service.ingest(
        IndexingRequest(
            source_path=source_path,
            course_id="course-123",
            module_id="module-2",
            document_id="doc-normalized",
            language="en",
        )
    )

    assert len(result.chunks) == 1
    assert result.chunks[0].text == "Binary trees are useful.\n\nThey support fast lookup."
    assert result.normalized_segment_count == 2


def test_ingestion_service_attaches_metadata_and_persists_chunks(tmp_path) -> None:
    source_path = tmp_path / "timed_captions.srt"
    source_path.write_text(
        "\n".join(
            [
                "1",
                "00:00:01,000 --> 00:00:04,000",
                "Instructor: Balanced trees stay shallow.",
                "",
                "2",
                "00:00:05,000 --> 00:00:07,000",
                "Instructor: They keep lookup time predictable.",
            ]
        ),
        encoding="utf-8",
    )

    document_repository = RecordingDocumentRepository()
    transcript_repository = RecordingTranscriptRepository()
    service = IngestionService(
        settings=Settings(),
        chunker=LessonAwareChunker(max_characters=200),
        document_repository=document_repository,
        transcript_repository=transcript_repository,
    )

    result = service.ingest(
        IndexingRequest(
            source_path=source_path,
            course_id="course-123",
            module_id="module-3",
            lesson_id="lesson-explicit",
            document_id="doc-srt",
            language="en",
            metadata={"ingestion_mode": "test"},
        )
    )

    chunk = result.chunks[0]

    assert chunk.course_id == "course-123"
    assert chunk.module_id == "module-3"
    assert chunk.lesson_id == "lesson-explicit"
    assert chunk.document_id == "doc-srt"
    assert chunk.language == "en"
    assert chunk.position == 0
    assert chunk.speaker == "Instructor"
    assert chunk.start_timestamp == 1.0
    assert chunk.end_timestamp == 7.0
    assert result.document_metadata["ingestion_mode"] == "test"
    assert document_repository.calls[0]["document_id"] == "doc-srt"
    assert len(transcript_repository.chunks) == 1


def test_chunker_respects_lesson_boundaries(tmp_path) -> None:
    source_path = tmp_path / "course_notes.txt"
    source_path.write_text(
        (
            "Lesson 1: Trees\n\n"
            "Alpha beta gamma.\n\n"
            "Delta epsilon.\n\n"
            "Lesson 2: Graphs\n\n"
            "Graph edges connect nodes."
        ),
        encoding="utf-8",
    )

    service = IngestionService(
        settings=Settings(),
        chunker=LessonAwareChunker(max_characters=80),
    )
    result = service.ingest(
        IndexingRequest(
            source_path=source_path,
            course_id="course-123",
            module_id="module-4",
            document_id="doc-lessons",
            language="en",
        )
    )

    assert len(result.chunks) == 2
    assert result.chunks[0].lesson_id == "lesson-1"
    assert result.chunks[0].text == "Alpha beta gamma.\n\nDelta epsilon."
    assert result.chunks[1].lesson_id == "lesson-2"
    assert result.chunks[1].text == "Graph edges connect nodes."
