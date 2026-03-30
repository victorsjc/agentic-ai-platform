# app/cost/analyzer.py
"""
CostAnalyzer — prompt data optimization analysis and cost reporting.

Detects verbose prompts, suggests context compression strategies,
and provides aggregated cost reports per tenant/model/period.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import structlog

log = structlog.get_logger(__name__)


@dataclass
class PromptAnalysis:
    """Result of analyzing a prompt for optimization opportunities."""

    token_count: int
    char_count: int
    density_ratio: float          # unique_words / total_tokens (0-1)
    is_verbose: bool
    suggestions: list[str] = field(default_factory=list)
    estimated_savings_tokens: int = 0


@dataclass
class CostReport:
    """Aggregated cost report for a tenant over a period."""

    tenant_id: str
    period: str
    total_usd: float
    by_model: dict[str, float] = field(default_factory=dict)
    by_agent_type: dict[str, float] = field(default_factory=dict)
    call_count: int = 0
    avg_cost_per_call: float = 0.0


class CostAnalyzer:
    """
    Analyzes LLM prompt quality and produces cost optimization hints.

    Thresholds are tunable and based on empirical data.
    """

    VERBOSE_DENSITY_THRESHOLD = 0.3   # below this → verbose prompt
    VERBOSE_TOKEN_THRESHOLD = 2000    # above this + low density → suggest compression

    def analyze_prompt(self, messages: list[dict], token_count: int) -> PromptAnalysis:
        """
        Analyzes a prompt for verbosity and optimization opportunities.

        Returns a PromptAnalysis with density ratio and compression suggestions.
        """
        full_text = " ".join(str(m.get("content", "")) for m in messages)
        char_count = len(full_text)
        words = full_text.split()
        unique_words = set(w.lower() for w in words)
        density = len(unique_words) / max(token_count, 1)

        suggestions: list[str] = []
        savings = 0

        is_verbose = density < self.VERBOSE_DENSITY_THRESHOLD and token_count > self.VERBOSE_TOKEN_THRESHOLD

        if is_verbose:
            suggestions.append(
                "Consider summarizing the system prompt — high repetition detected."
            )
            savings += int(token_count * 0.2)

        # Check for very long system message
        system_msgs = [m for m in messages if m.get("role") == "system"]
        if system_msgs:
            sys_len = sum(len(str(m.get("content", ""))) for m in system_msgs)
            if sys_len > 3000:
                suggestions.append(
                    "System message is very long (>3000 chars). "
                    "Consider using a shorter context window with retrieval."
                )
                savings += sys_len // 8  # rough token estimate

        # Check conversation history length
        user_msgs = [m for m in messages if m.get("role") in ("user", "assistant")]
        if len(user_msgs) > 20:
            suggestions.append(
                f"Conversation history has {len(user_msgs)} messages. "
                "Consider a sliding window (last N turns) or summarization."
            )
            savings += len(user_msgs) * 50

        analysis = PromptAnalysis(
            token_count=token_count,
            char_count=char_count,
            density_ratio=round(density, 3),
            is_verbose=is_verbose,
            suggestions=suggestions,
            estimated_savings_tokens=savings,
        )

        if is_verbose or suggestions:
            log.info(
                "cost.analyzer.verbose_prompt",
                token_count=token_count,
                density_ratio=analysis.density_ratio,
                suggestions=suggestions,
                estimated_savings_tokens=savings,
            )

        return analysis

    def build_report(
        self,
        records: list[dict],
        tenant_id: str,
        period: str = "today",
    ) -> CostReport:
        """
        Builds a cost report from a list of call records.

        Each record should have: cost_usd, model, agent_type.
        """
        total = sum(r.get("cost_usd", 0.0) for r in records)
        by_model: dict[str, float] = {}
        by_agent: dict[str, float] = {}

        for r in records:
            model = r.get("model", "unknown")
            agent = r.get("agent_type", "unknown")
            cost = r.get("cost_usd", 0.0)
            by_model[model] = by_model.get(model, 0.0) + cost
            by_agent[agent] = by_agent.get(agent, 0.0) + cost

        return CostReport(
            tenant_id=tenant_id,
            period=period,
            total_usd=round(total, 6),
            by_model={k: round(v, 6) for k, v in by_model.items()},
            by_agent_type={k: round(v, 6) for k, v in by_agent.items()},
            call_count=len(records),
            avg_cost_per_call=round(total / len(records), 8) if records else 0.0,
        )
