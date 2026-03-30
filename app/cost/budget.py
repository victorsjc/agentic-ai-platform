# app/cost/budget.py
"""
BudgetEnforcer — per-tenant, per-session cost budget control.
Persists consumption in Redis with TTL windows. Falls back to in-memory for tests.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import structlog
from opentelemetry import metrics

from app.cost.estimator import TokenEstimate
from app.exceptions.base import BudgetExceededError

log = structlog.get_logger(__name__)
_meter = metrics.get_meter("cost")
_budget_gauge = _meter.create_gauge(
    "agent.cost.budget_usage_ratio",
    description="Ratio of budget used (0.0-1.0) per tenant",
)


@dataclass
class BudgetConfig:
    daily_limit_usd: float = 10.0
    session_limit_usd: float = 1.0
    monthly_limit_usd: float = 100.0


class BudgetEnforcer:
    """
    Tracks and enforces LLM cost budgets per (tenant_id, session_id).

    Redis keys:
      - budget:{tenant_id}:session:{session_id}  → session spend (TTL=24h)
      - budget:{tenant_id}:daily                  → daily spend (TTL=24h)
      - budget:{tenant_id}:monthly                → monthly spend (TTL=30d)
    """

    _DAY_TTL: int = 86_400
    _MONTH_TTL: int = 86_400 * 30

    def __init__(
        self,
        redis_client=None,
        config: BudgetConfig | None = None,
    ) -> None:
        self._redis = redis_client
        self._config = config or BudgetConfig()
        # In-memory fallback (test/local mode)
        self._mem: dict[str, float] = {}

    # ── Internal helpers ──────────────────────────────────────────────────────

    async def _get(self, key: str) -> float:
        if self._redis is not None:
            val = await self._redis.get(key)
            return float(val) if val else 0.0
        return self._mem.get(key, 0.0)

    async def _incr(self, key: str, amount: float, ttl: int) -> float:
        if self._redis is not None:
            pipe = self._redis.pipeline()
            pipe.incrbyfloat(key, amount)
            pipe.expire(key, ttl)
            results = await pipe.execute()
            return float(results[0])
        new_val = self._mem.get(key, 0.0) + amount
        self._mem[key] = new_val
        return new_val

    # ── Public API ────────────────────────────────────────────────────────────

    async def check(
        self, estimate: TokenEstimate, tenant_id: str, session_id: str
    ) -> None:
        """Raises BudgetExceededError if estimated cost exceeds any limit."""
        cost = estimate.estimated_cost_usd

        session_key = f"budget:{tenant_id}:session:{session_id}"
        daily_key = f"budget:{tenant_id}:daily"

        session_spend = await self._get(session_key)
        daily_spend = await self._get(daily_key)

        if session_spend + cost > self._config.session_limit_usd:
            raise BudgetExceededError(
                f"Session budget exceeded for tenant '{tenant_id}'",
                detail={
                    "session_spend_usd": session_spend,
                    "estimated_usd": cost,
                    "limit_usd": self._config.session_limit_usd,
                },
            )

        if daily_spend + cost > self._config.daily_limit_usd:
            raise BudgetExceededError(
                f"Daily budget exceeded for tenant '{tenant_id}'",
                detail={
                    "daily_spend_usd": daily_spend,
                    "estimated_usd": cost,
                    "limit_usd": self._config.daily_limit_usd,
                },
            )

    async def record(
        self,
        actual_cost_usd: float,
        tenant_id: str,
        session_id: str,
    ) -> None:
        """Records the actual cost after a successful LLM call."""
        session_key = f"budget:{tenant_id}:session:{session_id}"
        daily_key = f"budget:{tenant_id}:daily"
        monthly_key = f"budget:{tenant_id}:monthly"

        await self._incr(session_key, actual_cost_usd, self._DAY_TTL)
        daily = await self._incr(daily_key, actual_cost_usd, self._DAY_TTL)
        await self._incr(monthly_key, actual_cost_usd, self._MONTH_TTL)

        ratio = daily / self._config.daily_limit_usd if self._config.daily_limit_usd else 0.0
        _budget_gauge.set(ratio, {"tenant_id": tenant_id})

        log.info(
            "cost.recorded",
            tenant_id=tenant_id,
            session_id=session_id,
            actual_cost_usd=actual_cost_usd,
            daily_spend_usd=daily,
            budget_ratio=round(ratio, 3),
        )
