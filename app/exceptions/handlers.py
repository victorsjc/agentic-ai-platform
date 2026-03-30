# app/exceptions/handlers.py
"""
Centralized FastAPI exception handlers.

All AgenticException subclasses are handled here with consistent logging and
OTel span error marking. Register via register_exception_handlers(app).
"""
from __future__ import annotations

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import ORJSONResponse
from opentelemetry import trace
from opentelemetry.trace import StatusCode

import structlog.contextvars

from app.exceptions.base import AgenticException
from app.exceptions.models import ErrorResponse

log = structlog.get_logger(__name__)


def _build_response(exc: AgenticException, request: Request) -> ORJSONResponse:
    """Builds a standardized ErrorResponse from an AgenticException."""
    ctx = structlog.contextvars.get_contextvars()
    error = ErrorResponse(
        code=exc.error_code,
        message=exc.message,
        detail=exc.detail,
        tenant_id=ctx.get("tenant_id", "unknown"),
        request_id=ctx.get("request_id", "unknown"),
    )

    log.warning(
        "agentic.exception",
        code=exc.error_code,
        message=exc.message,
        http_status=exc.http_status,
        path=request.url.path,
    )

    # Mark current OTel span as error
    span = trace.get_current_span()
    if span.is_recording():
        span.set_status(StatusCode.ERROR, exc.message)
        span.set_attribute("error.type", exc.error_code)

    return ORJSONResponse(
        status_code=exc.http_status,
        content=error.model_dump(),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Registers all exception handlers on the FastAPI app."""

    @app.exception_handler(AgenticException)
    async def agentic_exception_handler(
        request: Request, exc: AgenticException
    ) -> ORJSONResponse:
        return _build_response(exc, request)

    @app.exception_handler(Exception)
    async def generic_exception_handler(
        request: Request, exc: Exception
    ) -> ORJSONResponse:
        log.exception("unhandled.exception", path=request.url.path)
        span = trace.get_current_span()
        if span.is_recording():
            span.set_status(StatusCode.ERROR, str(exc))

        ctx = structlog.contextvars.get_contextvars()
        error = ErrorResponse(
            code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
            tenant_id=ctx.get("tenant_id", "unknown"),
            request_id=ctx.get("request_id", "unknown"),
        )
        return ORJSONResponse(status_code=500, content=error.model_dump())
