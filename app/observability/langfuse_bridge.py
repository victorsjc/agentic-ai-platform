# app/observability/langfuse_bridge.py
"""
Maps OTel span attributes to Langfuse semantics.

Langfuse v3 reads OTLP spans and infers the trace hierarchy automatically.
Reference: https://langfuse.com/docs/opentelemetry/get-started

The application code never imports the Langfuse SDK directly — it only creates
OTel spans with the attribute keys defined here.
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator

from opentelemetry import trace
from opentelemetry.trace import SpanKind, Status, StatusCode

from app.observability.otel import get_tracer

# ── Langfuse semantic attribute keys ─────────────────────────────────────────
LANGFUSE_ATTRS: dict[str, str] = {
    "session":    "langfuse.session.id",
    "user":       "langfuse.user.id",
    "trace_name": "langfuse.trace.name",
    "input":      "gen_ai.prompt",
    "output":     "gen_ai.completion",
    "model":      "gen_ai.request.model",
    "tokens_in":  "gen_ai.usage.input_tokens",
    "tokens_out": "gen_ai.usage.output_tokens",
    "cost":       "langfuse.cost_details.total",
}


@asynccontextmanager
async def agent_span(
    name: str,
    session_id: str,
    tenant_id: str,
    agent_type: str,
) -> AsyncGenerator[trace.Span, None]:
    """
    Async context manager that creates an agent span with Langfuse metadata.

    Usage::

        async with agent_span("agent.run", session_id, tenant_id, "rag") as span:
            span.set_attribute("custom.key", "value")
            result = await do_work()
    """
    tracer = get_tracer("agent")
    with tracer.start_as_current_span(name, kind=SpanKind.INTERNAL) as span:
        span.set_attribute(LANGFUSE_ATTRS["session"], session_id)
        span.set_attribute(LANGFUSE_ATTRS["user"], tenant_id)
        span.set_attribute(LANGFUSE_ATTRS["trace_name"], f"{agent_type}/{name}")
        span.set_attribute("tenant.id", tenant_id)
        span.set_attribute("agent.type", agent_type)
        try:
            yield span
        except Exception as exc:
            span.set_status(Status(StatusCode.ERROR, str(exc)))
            raise


def record_llm_call(
    span: trace.Span,
    model: str,
    prompt: Any,
    completion: Any,
    usage: dict[str, int],
    cost_usd: float,
) -> None:
    """Records LLM call metadata on an existing OTel span."""
    span.set_attribute(LANGFUSE_ATTRS["model"], model)
    span.set_attribute(LANGFUSE_ATTRS["input"], str(prompt))
    span.set_attribute(LANGFUSE_ATTRS["output"], str(completion))
    span.set_attribute(LANGFUSE_ATTRS["tokens_in"], usage.get("input_tokens", 0))
    span.set_attribute(LANGFUSE_ATTRS["tokens_out"], usage.get("output_tokens", 0))
    span.set_attribute(LANGFUSE_ATTRS["cost"], cost_usd)
