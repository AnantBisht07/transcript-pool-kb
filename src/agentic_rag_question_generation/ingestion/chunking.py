"""Deterministic chunking for normalized transcript units."""

from __future__ import annotations

from dataclasses import dataclass

from ..core.contracts import TranscriptChunk
from ..core.enums import SourceContentType
from .models import SourceSegment
from .utils import build_chunk_id


@dataclass(slots=True)
class LessonAwareChunker:
    """Builds lesson-aware transcript chunks ready for embeddings."""

    max_characters: int

    def chunk(
        self,
        segments: list[SourceSegment],
        *,
        course_id: str,
        module_id: str | None,
        document_id: str,
        source_type: SourceContentType,
        default_lesson_id: str | None = None,
        default_language: str | None = None,
    ) -> list[TranscriptChunk]:
        chunks: list[TranscriptChunk] = []
        buffer: list[SourceSegment] = []

        for segment in segments:
            for piece in self._split_segment(segment):
                piece_lesson_id = piece.lesson_id or default_lesson_id

                if buffer and (
                    piece_lesson_id != (buffer[0].lesson_id or default_lesson_id)
                    or self._buffer_length(buffer, piece.text) > self.max_characters
                ):
                    chunks.append(
                        self._build_chunk(
                            buffer,
                            chunk_position=len(chunks),
                            course_id=course_id,
                            module_id=module_id,
                            document_id=document_id,
                            source_type=source_type,
                            default_lesson_id=default_lesson_id,
                            default_language=default_language,
                        )
                    )
                    buffer = []

                buffer.append(
                    SourceSegment(
                        text=piece.text,
                        position=piece.position,
                        lesson_id=piece_lesson_id,
                        language=piece.language,
                        speaker=piece.speaker,
                        start_timestamp=piece.start_timestamp,
                        end_timestamp=piece.end_timestamp,
                        metadata=dict(piece.metadata),
                    )
                )

        if buffer:
            chunks.append(
                self._build_chunk(
                    buffer,
                    chunk_position=len(chunks),
                    course_id=course_id,
                    module_id=module_id,
                    document_id=document_id,
                    source_type=source_type,
                    default_lesson_id=default_lesson_id,
                    default_language=default_language,
                )
            )

        return chunks

    def _split_segment(self, segment: SourceSegment) -> list[SourceSegment]:
        if len(segment.text) <= self.max_characters:
            return [segment]

        words = segment.text.split()
        pieces: list[str] = []
        current_words: list[str] = []

        for word in words:
            if len(word) > self.max_characters:
                if current_words:
                    pieces.append(" ".join(current_words))
                    current_words = []
                pieces.extend(self._split_long_token(word))
                continue

            tentative = " ".join([*current_words, word]).strip()
            if current_words and len(tentative) > self.max_characters:
                pieces.append(" ".join(current_words))
                current_words = [word]
            else:
                current_words.append(word)

        if current_words:
            pieces.append(" ".join(current_words))

        return [
            SourceSegment(
                text=piece,
                position=(segment.position * 1000) + index,
                lesson_id=segment.lesson_id,
                language=segment.language,
                speaker=segment.speaker,
                start_timestamp=segment.start_timestamp,
                end_timestamp=segment.end_timestamp,
                metadata=dict(segment.metadata),
            )
            for index, piece in enumerate(pieces)
        ]

    def _split_long_token(self, token: str) -> list[str]:
        return [
            token[index : index + self.max_characters]
            for index in range(0, len(token), self.max_characters)
        ]

    def _buffer_length(self, buffer: list[SourceSegment], next_text: str) -> int:
        joined_text = "\n\n".join(
            [item.text for item in [*buffer, SourceSegment(text=next_text, position=0)]]
        )
        return len(joined_text)

    def _build_chunk(
        self,
        segments: list[SourceSegment],
        *,
        chunk_position: int,
        course_id: str,
        module_id: str | None,
        document_id: str,
        source_type: SourceContentType,
        default_lesson_id: str | None,
        default_language: str | None,
    ) -> TranscriptChunk:
        lesson_id = segments[0].lesson_id or default_lesson_id
        chunk_text = "\n\n".join(segment.text for segment in segments)
        languages = [segment.language for segment in segments if segment.language]
        speakers = [segment.speaker for segment in segments if segment.speaker]
        start_timestamps = [
            segment.start_timestamp
            for segment in segments
            if segment.start_timestamp is not None
        ]
        end_timestamps = [
            segment.end_timestamp
            for segment in segments
            if segment.end_timestamp is not None
        ]

        speaker = speakers[0] if speakers and len(set(speakers)) == 1 else None

        metadata = {
            "segment_positions": [segment.position for segment in segments],
            "speakers": sorted(set(speakers)) if speakers else [],
            "source_segment_count": len(segments),
        }

        return TranscriptChunk(
            chunk_id=build_chunk_id(document_id, lesson_id, chunk_position),
            document_id=document_id,
            course_id=course_id,
            module_id=module_id,
            lesson_id=lesson_id,
            source_type=source_type,
            text=chunk_text,
            position=chunk_position,
            language=languages[0] if languages else default_language,
            speaker=speaker,
            start_timestamp=start_timestamps[0] if start_timestamps else None,
            end_timestamp=end_timestamps[-1] if end_timestamps else None,
            metadata=metadata,
        )
