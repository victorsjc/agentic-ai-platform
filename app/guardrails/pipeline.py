# app/guardrails/pipeline.py
"""
GuardrailPipeline — chain of responsibility for input/output validation.

Steps run sequentially. Behavior is controlled by GuardrailMode:
  STRICT:     block or anonymize on any failure
  PERMISSIVE: log but don't block
  SHADOW:     log only, always allow
"""
from __future__ import annotations

import structlog

from app.guardrails.base import GuardrailMode, GuardrailResult, GuardrailStep

log = structlog.get_logger(__name__)


class GuardrailPipeline:
    """
    Executes guardrail steps in sequence.

    When a step fails with action="anonymize", the text is modified and
    the pipeline continues with the anonymized version.
    """

    def __init__(
        self,
        steps: list[GuardrailStep],
        mode: GuardrailMode = GuardrailMode.STRICT,
    ) -> None:
        self.steps = steps
        self.mode = mode

    async def check_input(self, text: str, context: dict) -> GuardrailResult:
        return await self._run(text, context, phase="input")

    async def check_output(self, text: str, context: dict) -> GuardrailResult:
        return await self._run(text, context, phase="output")

    async def check_tool_call(self, tool_name: str, arguments: dict, context: dict) -> GuardrailResult:
        """New phase for OWASP ASI02 tool validation."""
        # Convert arguments to string for generic guards or pass as metadata
        text = f"tool:{tool_name}({arguments})"
        ctx = {**context, "tool_name": tool_name, "tool_args": arguments}
        return await self._run(text, ctx, phase="tool_call")

    async def check_inter_agent(self, text: str, context: dict) -> GuardrailResult:
        """New phase for OWASP ASI07 inter-agent security."""
        return await self._run(text, context, phase="inter_agent")

    async def _run(self, text: str, context: dict, phase: str) -> GuardrailResult:
        current = text
        for step in self.steps:
            result = await step.check(current, {**context, "phase": phase})

            log.info(
                "guardrail.step",
                step=step.name,
                passed=result.passed,
                action=result.action,
                phase=phase,
                reason=result.reason or None,
            )

            if not result.passed:
                if self.mode == GuardrailMode.SHADOW:
                    continue  # log only, never block

                if self.mode == GuardrailMode.PERMISSIVE:
                    log.warning(
                        "guardrail.permissive_bypass",
                        step=step.name,
                        action=result.action,
                        reason=result.reason,
                    )
                    # In permissive mode, anonymize but don't block
                    if result.action == "anonymize" and result.modified_text:
                        current = result.modified_text
                    continue

                # STRICT mode
                if result.action == "anonymize" and result.modified_text:
                    current = result.modified_text  # modify and continue
                    continue

                return result  # block or retry

            if result.modified_text:
                current = result.modified_text

        return GuardrailResult(
            passed=True,
            action="allow",
            modified_text=current if current != text else None,
        )
