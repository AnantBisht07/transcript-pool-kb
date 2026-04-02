"""Test configuration."""

# ruff: noqa: E402

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from qdrant_client import QdrantClient

SRC_PATH = Path(__file__).resolve().parents[1] / "src"

if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from agentic_rag_question_generation.db.session import DatabaseSessionManager


@pytest.fixture
def db_session_manager(tmp_path) -> DatabaseSessionManager:
    database_path = tmp_path / "test.db"
    manager = DatabaseSessionManager(
        database_url=f"sqlite+pysqlite:///{database_path}",
        engine_kwargs={"connect_args": {"check_same_thread": False}},
    )
    manager.create_schema()
    yield manager
    manager.dispose()


@pytest.fixture
def qdrant_client() -> QdrantClient:
    client = QdrantClient(location=":memory:")
    yield client
    client.close()
