# app/exceptions/base.py
"""Centralized exception hierarchy for the Agentic AI Platform."""
from __future__ import annotations


class AgenticException(Exception):
    """Base exception for all framework errors."""

    http_status: int = 500
    error_code: str = "INTERNAL_ERROR"

    def __init__(self, message: str, detail: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail or {}


# ── LLM / Provider ───────────────────────────────────────────────────────────
class LLMProviderError(AgenticException):
    http_status = 502
    error_code = "LLM_PROVIDER_ERROR"


class LLMTimeoutError(LLMProviderError):
    http_status = 504
    error_code = "LLM_TIMEOUT"


class LLMRateLimitError(LLMProviderError):
    http_status = 429
    error_code = "LLM_RATE_LIMIT"


# ── Cost / Budget ─────────────────────────────────────────────────────────────
class BudgetExceededError(AgenticException):
    http_status = 402
    error_code = "BUDGET_EXCEEDED"


# ── Knowledge Base ────────────────────────────────────────────────────────────
class KnowledgeBaseError(AgenticException):
    http_status = 502
    error_code = "KB_ERROR"


# ── Memory ────────────────────────────────────────────────────────────────────
class MemoryStoreError(AgenticException):
    http_status = 502
    error_code = "MEMORY_ERROR"


# ── Guardrails ────────────────────────────────────────────────────────────────
class GuardrailBlockedError(AgenticException):
    http_status = 400
    error_code = "GUARDRAIL_BLOCKED"


class GuardrailRetryError(AgenticException):
    http_status = 422
    error_code = "GUARDRAIL_RETRY"


# ── Agent ─────────────────────────────────────────────────────────────────────
class AgentNotFoundError(AgenticException):
    http_status = 404
    error_code = "AGENT_NOT_FOUND"


class AgentDisabledError(AgenticException):
    http_status = 503
    error_code = "AGENT_DISABLED"


# ── Graph ─────────────────────────────────────────────────────────────────────
class GraphConfigError(AgenticException):
    http_status = 500
    error_code = "GRAPH_CONFIG_ERROR"


# ── Skills ────────────────────────────────────────────────────────────────────
class SkillNotFoundError(AgenticException):
    http_status = 404
    error_code = "SKILL_NOT_FOUND"


class SkillExecutionError(AgenticException):
    http_status = 500
    error_code = "SKILL_EXECUTION_ERROR"


# ── Resilience ────────────────────────────────────────────────────────────────
class CircuitOpenError(AgenticException):
    http_status = 503
    error_code = "CIRCUIT_OPEN"


class RateLimitError(AgenticException):
    http_status = 429
    error_code = "RATE_LIMIT"


class MaxRetriesExceededError(AgenticException):
    http_status = 503
    error_code = "MAX_RETRIES_EXCEEDED"


# ── MCP ───────────────────────────────────────────────────────────────────────
class MCPServerNotFoundError(AgenticException):
    http_status = 404
    error_code = "MCP_SERVER_NOT_FOUND"


class MCPConnectionError(AgenticException):
    http_status = 502
    error_code = "MCP_CONNECTION_ERROR"
