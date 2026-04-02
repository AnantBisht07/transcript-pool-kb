"""Offline ingestion components."""

from .chunking import LessonAwareChunker
from .indexing_service import IndexedDocumentResult, IndexingService
from .loaders import (
    DocumentLoaderRegistry,
    JsonDocumentLoader,
    PdfDocumentLoader,
    SrtDocumentLoader,
    TextDocumentLoader,
)
from .models import IndexingRequest, IndexingResult, LoadedDocument, SourceSegment
from .normalization import TextNormalizer
from .segmentation import LessonAwareSegmenter
from .service import IngestionService

__all__ = [
    "DocumentLoaderRegistry",
    "IndexedDocumentResult",
    "IndexingRequest",
    "IndexingResult",
    "IndexingService",
    "IngestionService",
    "JsonDocumentLoader",
    "LessonAwareChunker",
    "LessonAwareSegmenter",
    "LoadedDocument",
    "PdfDocumentLoader",
    "SourceSegment",
    "SrtDocumentLoader",
    "TextDocumentLoader",
    "TextNormalizer",
]
