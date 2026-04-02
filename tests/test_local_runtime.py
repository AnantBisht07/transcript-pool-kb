from __future__ import annotations

from fastapi.testclient import TestClient

from agentic_rag_question_generation.apps.api import create_app
from agentic_rag_question_generation.apps.dependencies import build_api_services
from agentic_rag_question_generation.core.enums import ProviderMode
from agentic_rag_question_generation.core.settings import Settings
from agentic_rag_question_generation.infra.task_queue import InlineTaskQueue
from agentic_rag_question_generation.ingestion.models import IndexingRequest


def test_local_mock_runtime_smoke_path(
    db_session_manager,
    qdrant_client,
    tmp_path,
) -> None:
    source_path = tmp_path / "balanced_trees.txt"
    source_path.write_text(
        (
            "Balanced trees keep lookup time predictable for large datasets. "
            "Rotations restore balance after insertions and deletions. "
            "Search operations remain efficient because the tree avoids extreme depth.\n\n"
            "Balanced binary search trees preserve ordering while limiting path growth. "
            "Rebalancing helps search, insert, and delete operations stay fast. "
            "Learners should connect balancing with predictable performance.\n\n"
            "Inorder traversal still visits data in sorted order after rotations. "
            "Rotations change structure without changing the underlying sequence. "
            "Engineers use balanced trees when they need stable ordering and fast lookup."
        ),
        encoding="utf-8",
    )

    settings = Settings(
        api_prefix="/api",
        provider_mode=ProviderMode.MOCK,
        export_directory=tmp_path / "exports",
        indexing_chunk_size_characters=140,
        context_min_chunk_count=1,
        context_min_token_count=10,
        retrieval_candidate_limit=4,
    )
    services = build_api_services(
        settings,
        session_manager=db_session_manager,
        qdrant_client=qdrant_client,
    )
    assert services.ingestion_agent is not None

    task_queue = InlineTaskQueue(
        workflow_service=services.workflow_service,
        ingestion_agent=services.ingestion_agent,
    )
    indexed_document_id = task_queue.enqueue_indexing_job(
        IndexingRequest(
            source_path=source_path,
            course_id="course-123",
            module_id="module-1",
            lesson_id="lesson-1",
            document_id="doc-balanced-trees",
        )
    )

    app = create_app(settings=settings, services=services, task_queue=task_queue)
    with TestClient(app) as client:
        submit_response = client.post(
            "/api/generation/jobs",
            json={
                "course_id": "course-123",
                "module_id": "module-1",
                "lesson_id": "lesson-1",
                "question_count": 1,
                "question_types": ["short_answer"],
                "difficulty": "medium",
                "output_format": "json",
            },
        )
        job_id = submit_response.json()["job_id"]
        status_response = client.get(f"/api/generation/jobs/{job_id}")
        questions_response = client.get(f"/api/generation/jobs/{job_id}/questions")
        export_response = client.get(f"/api/generation/jobs/{job_id}/export/json")

    assert indexed_document_id == "doc-balanced-trees"
    assert submit_response.status_code == 202
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "completed"
    assert status_response.json()["approved_question_count"] == 1
    assert questions_response.status_code == 200
    assert questions_response.json()["count"] == 1
    assert export_response.status_code == 200
    assert len(export_response.json()) == 1
    assert export_response.json()[0]["status"] == "approved"
