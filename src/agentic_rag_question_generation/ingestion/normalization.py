"""Deterministic normalization for transcript text."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .models import LoadedDocument, SourceSegment


@dataclass(slots=True)
class TextNormalizer:
    """Normalizes raw loader output without changing semantics."""

    def normalize_document(self, document: LoadedDocument) -> LoadedDocument:
        segments = [
            normalized
            for segment in document.segments
            if (normalized := self.normalize_segment(segment)) is not None
        ]
        return replace(document, segments=segments)

    def normalize_segment(self, segment: SourceSegment) -> SourceSegment | None:
        normalized_text = self.normalize_text(segment.text)
        if not normalized_text:
            return None
        return replace(
            segment,
            text=normalized_text,
            speaker=segment.speaker.strip() if segment.speaker else None,
        )

    def normalize_text(self, text: str) -> str:
        text = text.replace("\ufeff", "").replace("\x00", "")
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
        compacted_lines: list[str] = []

        for line in lines:
            if not line:
                if compacted_lines and compacted_lines[-1] != "":
                    compacted_lines.append("")
                continue
            compacted_lines.append(line)

        while compacted_lines and compacted_lines[0] == "":
            compacted_lines.pop(0)
        while compacted_lines and compacted_lines[-1] == "":
            compacted_lines.pop()

        return "\n".join(compacted_lines)

