# app/core/context.py
"""Request context — tenant + session IDs propagated throughout the request lifecycle."""
from __future__ import annotations

import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Immutable per-request context carrying tenant and session identifiers."""

    tenant_id: str
    session_id: str
    request_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str | None = None
    agent_type: str | None = None

    @classmethod
    def default(cls) -> "RequestContext":
        return cls(tenant_id="default", session_id=str(uuid.uuid4()))

    @classmethod
    def from_headers(
        cls,
        tenant_id: str = "default",
        session_id: str | None = None,
        user_id: str | None = None,
    ) -> "RequestContext":
        return cls(
            tenant_id=tenant_id,
            session_id=session_id or str(uuid.uuid4()),
            user_id=user_id,
        )


# ── Context variable (propagated across async boundaries) ────────────────────
_request_context: ContextVar[RequestContext] = ContextVar(
    "_request_context",
    default=RequestContext.default(),
)


def get_current_context() -> RequestContext:
    """Returns the RequestContext bound to the current coroutine."""
    return _request_context.get()


def set_current_context(ctx: RequestContext) -> None:
    """Binds a RequestContext to the current coroutine."""
    _request_context.set(ctx)
