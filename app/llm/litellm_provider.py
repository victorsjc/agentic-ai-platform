# app/llm/litellm_provider.py
"""
LiteLLM hub — centralized gateway for ALL LLM calls.

Every call to any LLM provider (Ollama, OpenAI, Anthropic, Gemini, etc.) goes
through this class. It integrates:
  1. Token estimation (tiktoken) BEFORE the call
  2. Budget enforcement BEFORE the call
  3. The actual LiteLLM async call (single code path, all providers)
  4. Cost recording AFTER the call
  5. OTel span attributes for Langfuse tracing
"""
from __future__ import annotations

from typing import Any

import structlog
from opentelemetry import trace

from app.cost.budget import BudgetEnforcer
from app.cost.estimator import TokenEstimator
from app.observability.langfuse_bridge import record_llm_call

log = structlog.get_logger(__name__)


class LLMResponse:
    """Normalized LLM response regardless of provider."""

    def __init__(
        self,
        content: str,
        model: str,
        usage: dict[str, int],
        cost_usd: float = 0.0,
    ) -> None:
        self.content = content
        self.model = model
        self.usage = usage
        self.cost_usd = cost_usd

    @classmethod
    def from_litellm(cls, response: Any) -> "LLMResponse":
        """Converts a LiteLLM ModelResponse to LLMResponse."""
        usage = {}
        if hasattr(response, "usage") and response.usage:
            usage = {
                "input_tokens": getattr(response.usage, "prompt_tokens", 0),
                "output_tokens": getattr(response.usage, "completion_tokens", 0),
                "total_tokens": getattr(response.usage, "total_tokens", 0),
            }

        content = ""
        if response.choices:
            msg = response.choices[0].message
            content = getattr(msg, "content", "") or ""
            # Handle tool_calls
            if not content and hasattr(msg, "tool_calls") and msg.tool_calls:
                content = str([tc.model_dump() for tc in msg.tool_calls])

        cost = 0.0
        try:
            import litellm
            cost = litellm.completion_cost(completion_response=response) or 0.0
        except Exception:
            pass

        return cls(
            content=content,
            model=response.model or "unknown",
            usage=usage,
            cost_usd=cost,
        )


class LiteLLMProvider:
    """
    Centralized LiteLLM hub — the ONLY entry point for any LLM call.

    Parameters
    ----------
    default_model: Model identifier (e.g. "ollama/llama3.2" or "gpt-4o").
    api_base:      Base URL for Ollama or proxy servers.
    cost_estimator: TokenEstimator instance (injected).
    budget_enforcer: BudgetEnforcer instance (injected).
    """

    def __init__(
        self,
        default_model: str = "ollama/llama3.2",
        api_base: str | None = None,
        cost_estimator: TokenEstimator | None = None,
        budget_enforcer: BudgetEnforcer | None = None,
    ) -> None:
        self.default_model = default_model
        self.api_base = api_base
        self._estimator = cost_estimator or TokenEstimator()
        self._budget = budget_enforcer or BudgetEnforcer()

    async def complete(
        self,
        messages: list[dict],
        model: str | None = None,
        tenant_id: str = "default",
        session_id: str = "default",
        max_tokens: int = 1024,
        temperature: float = 0.7,
        **kwargs: Any,
    ) -> dict:
        """
        Executes an LLM completion request through LiteLLM.

        Returns a plain dict with at minimum: content, model, usage, cost_usd.
        """
        import litellm

        resolved_model = model or self.default_model

        # 1. Estimate cost BEFORE calling
        estimate = self._estimator.estimate_messages(
            messages, resolved_model, max_output_tokens=max_tokens
        )

        # 2. Enforce budget BEFORE calling
        await self._budget.check(estimate, tenant_id, session_id)

        log.info(
            "llm.call.start",
            model=resolved_model,
            input_tokens=estimate.input_tokens,
            estimated_cost_usd=estimate.estimated_cost_usd,
        )

        # 3. Build kwargs
        call_kwargs: dict[str, Any] = {
            "model": resolved_model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            **kwargs,
        }
        if self.api_base:
            call_kwargs["api_base"] = self.api_base

        # 4. Call LiteLLM
        response = await litellm.acompletion(**call_kwargs)
        result = LLMResponse.from_litellm(response)

        # 5. Record actual cost AFTER the call
        await self._budget.record(result.cost_usd, tenant_id, session_id)

        # 6. Add Langfuse attributes to current span (if any)
        span = trace.get_current_span()
        if span.is_recording():
            record_llm_call(
                span=span,
                model=result.model,
                prompt=messages,
                completion=result.content,
                usage=result.usage,
                cost_usd=result.cost_usd,
            )

        log.info(
            "llm.call.complete",
            model=result.model,
            output_tokens=result.usage.get("output_tokens", 0),
            cost_usd=result.cost_usd,
        )

        return {
            "content": result.content,
            "model": result.model,
            "usage": result.usage,
            "cost": result.cost_usd,
        }
