# app/guardrails/base.py
"""Base types for the guardrails pipeline."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class GuardrailMode(StrEnum):
    STRICT = "strict"        # blocks any failure
    PERMISSIVE = "permissive"  # logs but does not block
    SHADOW = "shadow"        # logs only, never blocks


@dataclass
class GuardrailResult:
    passed: bool
    action: str                          # "allow" | "block" | "anonymize" | "retry"
    step_name: str = ""
    reason: str = ""
    modified_text: str | None = None
    metadata: dict = field(default_factory=dict)


class GuardrailStep(Protocol):
    name: str

    async def check(
        self, text: str, context: dict
    ) -> GuardrailResult: ...
