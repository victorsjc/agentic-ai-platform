# app/agents/base.py
"""
Protocol (structural interface) definitions for all major framework components.

Business logic never imports concrete implementations — it only depends on
these Protocols. The DI container resolves the actual types at runtime.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


# ── LLM Provider ─────────────────────────────────────────────────────────────
@runtime_checkable
class LLMProvider(Protocol):
    async def complete(
        self,
        messages: list[dict],
        model: str | None = None,
        **kwargs: Any,
    ) -> dict: ...


# ── Knowledge Base ────────────────────────────────────────────────────────────
@runtime_checkable
class KnowledgeBase(Protocol):
    async def search(
        self,
        query: str,
        top_k: int = 5,
        tenant_id: str | None = None,
    ) -> list[dict]: ...

    async def ingest(self, documents: list[dict]) -> None: ...


# ── Memory Store ──────────────────────────────────────────────────────────────
@runtime_checkable
class MemoryStore(Protocol):
    async def get(self, session_id: str) -> list[dict]: ...
    async def append(self, session_id: str, message: dict) -> None: ...
    async def clear(self, session_id: str) -> None: ...


# ── Guardrails ────────────────────────────────────────────────────────────────
@dataclass
class GuardrailResult:
    passed: bool
    action: str                          # "allow" | "block" | "anonymize" | "retry"
    step_name: str = ""
    reason: str = ""
    modified_text: str | None = None
    metadata: dict = field(default_factory=dict)


@runtime_checkable
class GuardrailsEngine(Protocol):
    async def check_input(
        self, text: str, context: dict
    ) -> GuardrailResult: ...

    async def check_output(
        self, text: str, context: dict
    ) -> GuardrailResult: ...
