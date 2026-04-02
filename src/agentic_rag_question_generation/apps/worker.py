"""Worker application entrypoint."""

from __future__ import annotations

from celery import Celery

from ..core.enums import Environment
from ..core.settings import Settings, get_settings
from .tasks import register_worker_tasks


def create_worker_app(settings: Settings | None = None) -> Celery:
    """Create the worker app without requiring a running broker."""

    resolved_settings = settings or get_settings()
    worker = Celery(
        "agentic_rag_question_generation",
        broker=resolved_settings.celery_broker_url,
        backend=resolved_settings.celery_result_backend,
    )
    worker.conf.update(
        task_default_queue=resolved_settings.celery_queue_name,
        task_always_eager=(
            resolved_settings.celery_task_always_eager
            or resolved_settings.environment == Environment.TESTING
        ),
        task_eager_propagates=resolved_settings.celery_task_eager_propagates,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
    )
    register_worker_tasks(worker)
    return worker


worker_app = create_worker_app()
