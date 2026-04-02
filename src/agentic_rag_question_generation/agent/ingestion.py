"""Ingestion agent orchestration for offline indexing."""

from __future__ import annotations

from dataclasses import dataclass

from ..ingestion.indexing_service import IndexingService
from ..ingestion.models import IndexingRequest, IndexingResult
from ..ingestion.service import IngestionService


@dataclass(slots=True)
class IngestionAgent:
    """Thin orchestration layer for the offline indexing flow."""

    service: IngestionService
    indexing_service: IndexingService | None = None

    def index(self, request: IndexingRequest) -> IndexingResult:
        result = self.service.ingest(request)
        if self.indexing_service is not None:
            self.indexing_service.index_document(result)
        return result
