# app/guardrails/deterministic.py
"""Fast deterministic guardrail — no LLM calls, runs first in pipeline."""
from __future__ import annotations

import re

from app.guardrails.base import GuardrailResult


class DeterministicGuardrail:
    """Verifies length limits and regex patterns — zero cost, runs instantly."""

    name = "deterministic"

    def __init__(self, config: dict) -> None:
        self.max_length: int = config.get("max_input_length", 8000)
        self.blocked_patterns: list[re.Pattern] = [
            re.compile(p, re.IGNORECASE)
            for p in config.get("blocked_patterns", [])
        ]
        self.required_patterns: list[re.Pattern] = [
            re.compile(p) for p in config.get("required_patterns", [])
        ]

    async def check(self, text: str, context: dict) -> GuardrailResult:
        if len(text) > self.max_length:
            return GuardrailResult(
                passed=False,
                action="block",
                step_name=self.name,
                reason=f"Input exceeds {self.max_length} characters",
            )
        for pat in self.blocked_patterns:
            if pat.search(text):
                return GuardrailResult(
                    passed=False,
                    action="block",
                    step_name=self.name,
                    reason=f"Blocked pattern detected: {pat.pattern}",
                )
        for pat in self.required_patterns:
            if not pat.search(text):
                return GuardrailResult(
                    passed=False,
                    action="block",
                    step_name=self.name,
                    reason=f"Required pattern missing: {pat.pattern}",
                )
        return GuardrailResult(passed=True, action="allow", step_name=self.name)
