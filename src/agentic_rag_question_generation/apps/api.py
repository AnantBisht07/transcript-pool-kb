"""FastAPI application entrypoint."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import UUID

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response

from ..core.enums import HealthStatus, JobState, OutputFormat
from ..core.interfaces import ProviderHealthCheckerProtocol
from ..core.settings import Settings, get_settings
from ..generation.workflow_service import GenerationWorkflowService
from ..infra.factories import build_provider_health_checker
from ..infra.task_queue import CeleryTaskQueue
from .dependencies import ApiServices, build_api_services
from .schemas import (
    ApprovedQuestionsResponse,
    ErrorDetail,
    ErrorResponse,
    GenerationRequestPayload,
    HealthResponse,
    JobStatusResponse,
    JobSubmissionResponse,
    ProviderHealthResponse,
)
from .worker import create_worker_app

logger = logging.getLogger(__name__)


class ApiError(Exception):
    """Structured API exception that avoids leaking internal details."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: list[dict[str, object]] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or []


def create_app(
    settings: Settings | None = None,
    *,
    services: ApiServices | None = None,
    task_queue: object | None = None,
    provider_health_checker: ProviderHealthCheckerProtocol | None = None,
) -> FastAPI:
    """Create the HTTP application without touching external services on startup."""

    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved_settings
        app.state.api_services = services
        app.state.owns_api_services = False
        app.state.task_queue = task_queue
        app.state.provider_health_checker = provider_health_checker
        yield
        api_services = getattr(app.state, "api_services", None)
        if api_services is not None and getattr(app.state, "owns_api_services", False):
            api_services.dispose()

    app = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        lifespan=lifespan,
    )
    _register_exception_handlers(app)
    _register_system_routes(app, resolved_settings)
    _register_generation_routes(app, resolved_settings)
    return app


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(
                error=ErrorDetail(
                    code=exc.code,
                    message=exc.message,
                    details=exc.details,
                )
            ).model_dump(mode="json"),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        _: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="request_validation_error",
                    message="Request validation failed.",
                    details=[
                        {
                            "location": [str(part) for part in error["loc"]],
                            "message": error["msg"],
                            "type": error["type"],
                        }
                        for error in exc.errors()
                    ],
                )
            ).model_dump(mode="json"),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_api_exception", exc_info=exc)
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="internal_server_error",
                    message="An internal server error occurred.",
                )
            ).model_dump(mode="json"),
        )


def _register_system_routes(app: FastAPI, settings: Settings) -> None:
    @app.get("/health", response_model=HealthResponse, tags=["system"])
    async def healthcheck() -> HealthResponse:
        return HealthResponse(
            status=HealthStatus.OK,
            provider_mode=settings.resolved_provider_mode,
            environment=settings.environment,
        )

    @app.get(
        "/health/providers",
        response_model=ProviderHealthResponse,
        responses={503: {"model": ProviderHealthResponse}},
        tags=["system"],
    )
    async def provider_healthcheck(request: Request) -> JSONResponse:
        checker = _get_provider_health_checker(request)
        report = checker.check_all()
        response_model = ProviderHealthResponse.model_validate(report.model_dump(mode="python"))
        return JSONResponse(
            status_code=200 if report.status is not HealthStatus.DEGRADED else 503,
            content=response_model.model_dump(mode="json"),
        )


def _register_generation_routes(app: FastAPI, settings: Settings) -> None:
    router = APIRouter(
        prefix=f"{settings.api_prefix}/generation",
        tags=["generation"],
    )

    @router.post(
        "/jobs",
        response_model=JobSubmissionResponse,
        status_code=202,
        responses={
            422: {"model": ErrorResponse},
            500: {"model": ErrorResponse},
            503: {"model": ErrorResponse},
        },
    )
    async def submit_generation_request(
        payload: GenerationRequestPayload,
        request: Request,
    ) -> JobSubmissionResponse:
        workflow_service = _get_workflow_service(request)
        task_queue = _get_task_queue(request)
        generation_request = payload.to_domain()
        job = workflow_service.submit_job(generation_request)
        try:
            task_queue.enqueue_generation_job(
                job_id=job.job_id,
                request=generation_request,
            )
        except Exception as exc:
            raise ApiError(
                status_code=503,
                code="task_enqueue_failed",
                message="The generation workflow could not be queued.",
            ) from exc
        return JobSubmissionResponse.from_job(job)

    @router.get(
        "/jobs/{job_id}",
        response_model=JobStatusResponse,
        responses={404: {"model": ErrorResponse}},
    )
    async def get_job_status(job_id: UUID, request: Request) -> JobStatusResponse:
        workflow_service = _get_workflow_service(request)
        job = workflow_service.get_job(job_id)
        if job is None:
            raise ApiError(
                status_code=404,
                code="job_not_found",
                message=f"Job '{job_id}' was not found.",
            )
        return JobStatusResponse.from_domain(
            job,
            approved_question_count=len(workflow_service.list_questions(job_id)),
            exports=workflow_service.list_exports(job_id),
        )

    @router.get(
        "/jobs/{job_id}/questions",
        response_model=ApprovedQuestionsResponse,
        responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    )
    async def fetch_approved_questions(
        job_id: UUID,
        request: Request,
    ) -> ApprovedQuestionsResponse:
        workflow_service = _get_workflow_service(request)
        _ensure_job_completed(workflow_service, job_id)
        questions = workflow_service.list_questions(job_id)
        if not questions:
            raise ApiError(
                status_code=404,
                code="approved_questions_not_found",
                message=f"Job '{job_id}' has no approved questions.",
            )
        return ApprovedQuestionsResponse.from_domain(job_id=job_id, questions=questions)

    @router.get(
        "/jobs/{job_id}/export/json",
        responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    )
    async def export_questions_json(job_id: UUID, request: Request) -> Response:
        artifact = _export_job_or_raise(
            _get_workflow_service(request),
            job_id,
            output_format=OutputFormat.JSON,
        )
        return _build_export_response(
            filename=f"{job_id}.json",
            media_type="application/json",
            payload=artifact.payload,
        )

    @router.get(
        "/jobs/{job_id}/export/csv",
        responses={404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
    )
    async def export_questions_csv(job_id: UUID, request: Request) -> Response:
        artifact = _export_job_or_raise(
            _get_workflow_service(request),
            job_id,
            output_format=OutputFormat.CSV,
        )
        return _build_export_response(
            filename=f"{job_id}.csv",
            media_type="text/csv",
            payload=artifact.payload,
        )

    app.include_router(router)


def _get_workflow_service(request: Request) -> GenerationWorkflowService:
    api_services = getattr(request.app.state, "api_services", None)
    if api_services is None:
        api_services = build_api_services(request.app.state.settings)
        request.app.state.api_services = api_services
        request.app.state.owns_api_services = True
    return api_services.workflow_service


def _get_task_queue(request: Request):
    task_queue = getattr(request.app.state, "task_queue", None)
    if task_queue is None:
        task_queue = CeleryTaskQueue(create_worker_app(request.app.state.settings))
        request.app.state.task_queue = task_queue
    return task_queue


def _get_provider_health_checker(request: Request) -> ProviderHealthCheckerProtocol:
    checker = getattr(request.app.state, "provider_health_checker", None)
    if checker is None:
        checker = build_provider_health_checker(request.app.state.settings)
        request.app.state.provider_health_checker = checker
    return checker


def _ensure_job_completed(
    workflow_service: GenerationWorkflowService,
    job_id: UUID,
) -> None:
    job = workflow_service.get_job(job_id)
    if job is None:
        raise ApiError(
            status_code=404,
            code="job_not_found",
            message=f"Job '{job_id}' was not found.",
        )
    if job.status is not JobState.COMPLETED:
        raise ApiError(
            status_code=409,
            code="job_not_ready",
            message=f"Job '{job_id}' has not completed yet.",
        )


def _export_job_or_raise(
    workflow_service: GenerationWorkflowService,
    job_id: UUID,
    *,
    output_format: OutputFormat,
):
    try:
        return workflow_service.export_job(
            job_id=job_id,
            output_format=output_format,
        )
    except KeyError as exc:
        raise ApiError(
            status_code=404,
            code="job_not_found",
            message=str(exc).strip("'"),
        ) from exc
    except RuntimeError as exc:
        raise ApiError(
            status_code=409,
            code="job_not_ready",
            message=str(exc),
        ) from exc
    except ValueError as exc:
        raise ApiError(
            status_code=404,
            code="approved_questions_not_found",
            message=str(exc),
        ) from exc


def _build_export_response(
    *,
    filename: str,
    media_type: str,
    payload: str,
) -> Response:
    return Response(
        content=payload,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


app = create_app()
