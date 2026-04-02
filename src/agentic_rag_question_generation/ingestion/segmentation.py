"""Segmentation utilities for offline indexing."""

from __future__ import annotations

import re
from dataclasses import dataclass

from .models import LoadedDocument, SourceSegment
from .utils import slugify_identifier


@dataclass(slots=True)
class LessonAwareSegmenter:
    """Splits normalized document content into deterministic lesson-aware units."""

    lesson_heading_pattern: re.Pattern[str] = re.compile(
        r"^(?P<prefix>lesson|module|chapter|section)\s+"
        r"(?P<label>[A-Za-z0-9._-]+)(?:\s*[:\-]\s*(?P<title>.*))?$",
        re.IGNORECASE,
    )

    def segment(
        self,
        document: LoadedDocument,
        *,
        default_lesson_id: str | None = None,
        detect_lesson_headings: bool = True,
    ) -> list[SourceSegment]:
        current_lesson_id = default_lesson_id
        segmented: list[SourceSegment] = []
        next_position = 0

        for segment in document.segments:
            for block in self._explode_segment(segment):
                detected_lesson_id = block.lesson_id

                if detected_lesson_id is None and detect_lesson_headings:
                    detected_lesson_id = self._match_lesson_heading(block.text)
                    if detected_lesson_id is not None:
                        current_lesson_id = detected_lesson_id
                        continue

                lesson_id = detected_lesson_id or current_lesson_id or default_lesson_id

                segmented.append(
                    SourceSegment(
                        text=block.text,
                        position=next_position,
                        lesson_id=lesson_id,
                        language=block.language,
                        speaker=block.speaker,
                        start_timestamp=block.start_timestamp,
                        end_timestamp=block.end_timestamp,
                        metadata=dict(block.metadata),
                    )
                )
                next_position += 1

        return segmented

    def _explode_segment(self, segment: SourceSegment) -> list[SourceSegment]:
        blocks = [item.strip() for item in segment.text.split("\n\n") if item.strip()]
        if not blocks:
            return []

        if len(blocks) == 1:
            return [segment]

        exploded: list[SourceSegment] = []
        for index, block in enumerate(blocks):
            exploded.append(
                SourceSegment(
                    text=block,
                    position=(segment.position * 1000) + index,
                    lesson_id=segment.lesson_id,
                    language=segment.language,
                    speaker=segment.speaker,
                    start_timestamp=segment.start_timestamp,
                    end_timestamp=segment.end_timestamp,
                    metadata=dict(segment.metadata),
                )
            )
        return exploded

    def _match_lesson_heading(self, text: str) -> str | None:
        match = self.lesson_heading_pattern.match(text.strip())
        if match is None:
            return None
        prefix = match.group("prefix").lower()
        label = slugify_identifier(match.group("label"))
        return f"{prefix}-{label}"

