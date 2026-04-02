"""Source document loaders for offline indexing."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from ..core.enums import SourceContentType
from .models import IndexingRequest, LoadedDocument, SourceSegment
from .utils import default_document_id, srt_timestamp_to_seconds


class UnsupportedSourceTypeError(ValueError):
    """Raised when no loader is available for a file extension."""


@dataclass(slots=True)
class TextDocumentLoader:
    """Loader for plain-text transcript files."""

    extensions: tuple[str, ...] = (".txt",)

    def load(self, request: IndexingRequest) -> LoadedDocument:
        text = request.source_path.read_text(encoding="utf-8-sig")
        return LoadedDocument(
            document_id=request.document_id or default_document_id(request.source_path),
            source_type=SourceContentType.TXT,
            source_path=request.source_path,
            source_uri=request.source_uri or str(request.source_path.resolve()),
            language=request.language,
            metadata={"loader": "txt"},
            segments=[SourceSegment(text=text, position=0, language=request.language)],
        )


@dataclass(slots=True)
class SrtDocumentLoader:
    """Loader for subtitle transcript files."""

    extensions: tuple[str, ...] = (".srt",)
    _timestamp_pattern: re.Pattern[str] = field(
        default=re.compile(
            r"^(?P<start>\d{2}:\d{2}:\d{2}[,.]\d{3})\s+-->\s+"
            r"(?P<end>\d{2}:\d{2}:\d{2}[,.]\d{3})$"
        ),
        init=False,
        repr=False,
    )
    _speaker_pattern: re.Pattern[str] = field(
        default=re.compile(r"^(?P<speaker>[A-Za-z][A-Za-z0-9 _-]{0,40}):\s*(?P<text>.+)$"),
        init=False,
        repr=False,
    )

    def load(self, request: IndexingRequest) -> LoadedDocument:
        content = request.source_path.read_text(encoding="utf-8-sig")
        blocks = re.split(r"\n{2,}", content.replace("\r\n", "\n").replace("\r", "\n").strip())
        segments: list[SourceSegment] = []

        for position, block in enumerate(filter(None, (item.strip() for item in blocks))):
            lines = [line.strip() for line in block.split("\n") if line.strip()]
            if not lines:
                continue
            if lines[0].isdigit():
                lines = lines[1:]
            if len(lines) < 2:
                continue
            timestamp_match = self._timestamp_pattern.match(lines[0])
            if timestamp_match is None:
                raise ValueError(f"Invalid SRT timestamp block in '{request.source_path}'.")

            text = " ".join(lines[1:]).strip()
            speaker = None
            speaker_match = self._speaker_pattern.match(text)
            if speaker_match is not None:
                speaker = speaker_match.group("speaker").strip()
                text = speaker_match.group("text").strip()

            segments.append(
                SourceSegment(
                    text=text,
                    position=position,
                    language=request.language,
                    speaker=speaker,
                    start_timestamp=srt_timestamp_to_seconds(timestamp_match.group("start")),
                    end_timestamp=srt_timestamp_to_seconds(timestamp_match.group("end")),
                )
            )

        return LoadedDocument(
            document_id=request.document_id or default_document_id(request.source_path),
            source_type=SourceContentType.SRT,
            source_path=request.source_path,
            source_uri=request.source_uri or str(request.source_path.resolve()),
            language=request.language,
            metadata={"loader": "srt"},
            segments=segments,
        )


@dataclass(slots=True)
class JsonDocumentLoader:
    """Loader for structured transcript JSON files."""

    extensions: tuple[str, ...] = (".json",)

    def load(self, request: IndexingRequest) -> LoadedDocument:
        payload = json.loads(request.source_path.read_text(encoding="utf-8-sig"))

        document_metadata: dict[str, object] = {"loader": "json"}
        language = request.language
        segments_payload: Iterable[object]

        if isinstance(payload, dict):
            document_metadata.update(payload.get("metadata", {}))
            language = payload.get("language", language)
            if "segments" in payload and isinstance(payload["segments"], list):
                segments_payload = payload["segments"]
            elif "text" in payload:
                segments_payload = [{"text": payload["text"]}]
            elif "content" in payload:
                segments_payload = [{"text": payload["content"]}]
            else:
                raise ValueError(f"Unsupported JSON transcript format in '{request.source_path}'.")
        elif isinstance(payload, list):
            segments_payload = payload
        else:
            raise ValueError(f"Unsupported JSON transcript format in '{request.source_path}'.")

        segments = [
            self._segment_from_payload(item, position=index, default_language=language)
            for index, item in enumerate(segments_payload)
        ]

        return LoadedDocument(
            document_id=request.document_id or default_document_id(request.source_path),
            source_type=SourceContentType.JSON,
            source_path=request.source_path,
            source_uri=request.source_uri or str(request.source_path.resolve()),
            language=language,
            metadata=document_metadata,
            segments=segments,
        )

    def _segment_from_payload(
        self,
        payload: object,
        *,
        position: int,
        default_language: str | None,
    ) -> SourceSegment:
        if not isinstance(payload, dict) or "text" not in payload:
            raise ValueError("JSON transcript segments must be objects that include 'text'.")

        return SourceSegment(
            text=str(payload["text"]),
            position=position,
            lesson_id=self._optional_str(payload.get("lesson_id")),
            language=self._optional_str(payload.get("language")) or default_language,
            speaker=self._optional_str(payload.get("speaker")),
            start_timestamp=self._optional_float(payload.get("start_timestamp")),
            end_timestamp=self._optional_float(payload.get("end_timestamp")),
            metadata=dict(payload.get("metadata", {})),
        )

    @staticmethod
    def _optional_str(value: object) -> str | None:
        return str(value) if value is not None else None

    @staticmethod
    def _optional_float(value: object) -> float | None:
        return float(value) if value is not None else None


@dataclass(slots=True)
class PdfDocumentLoader:
    """Placeholder loader interface for future PDF parsing."""

    extensions: tuple[str, ...] = (".pdf",)

    def load(self, request: IndexingRequest) -> LoadedDocument:
        raise NotImplementedError(
            "PDF parsing is intentionally left as a placeholder for a later phase."
        )


@dataclass(slots=True)
class DocumentLoaderRegistry:
    """Resolves source documents to the appropriate loader."""

    loaders: list[object] = field(
        default_factory=lambda: [
            TextDocumentLoader(),
            SrtDocumentLoader(),
            JsonDocumentLoader(),
            PdfDocumentLoader(),
        ]
    )

    def load(self, request: IndexingRequest) -> LoadedDocument:
        loader = self.resolve(request.source_path.suffix.lower())
        return loader.load(request)

    def resolve(self, extension: str) -> object:
        for loader in self.loaders:
            if extension in loader.extensions:
                return loader
        raise UnsupportedSourceTypeError(f"Unsupported source extension '{extension}'.")

