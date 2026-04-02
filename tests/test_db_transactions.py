from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from agentic_rag_question_generation.core.contracts import JobStatus
from agentic_rag_question_generation.core.enums import JobState
from agentic_rag_question_generation.db.models import GenerationJobRecord
from agentic_rag_question_generation.db.repositories import JobRepository


def test_job_persistence_rolls_back_failed_transaction(db_session_manager) -> None:
    job_repository = JobRepository(db_session_manager)
    job_id = uuid4()
    request_id = uuid4()

    job_repository.create_job(
        JobStatus(
            job_id=job_id,
            request_id=request_id,
            status=JobState.PENDING,
        )
    )

    with pytest.raises(IntegrityError):
        job_repository.create_job(
            JobStatus(
                job_id=job_id,
                request_id=request_id,
                status=JobState.GENERATING,
            )
        )

    with db_session_manager.session() as session:
        total_jobs = session.scalar(select(func.count()).select_from(GenerationJobRecord))

    assert total_jobs == 1
    assert job_repository.get_job(job_id).status is JobState.PENDING
