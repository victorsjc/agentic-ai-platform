# app/exceptions/models.py
"""Standardized error response model for all API endpoints."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    """Standardized error response returned by all exception handlers."""

    error_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    code: str
    message: str
    detail: dict = Field(default_factory=dict)
    tenant_id: str = "unknown"
    request_id: str = "unknown"
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "error_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
                    "code": "GUARDRAIL_BLOCKED",
                    "message": "Input blocked by content policy",
                    "detail": {"step": "deterministic", "pattern": ".*forbidden.*"},
                    "tenant_id": "acme",
                    "request_id": "abc-123",
                    "timestamp": "2025-01-01T00:00:00+00:00",
                }
            ]
        }
    }
