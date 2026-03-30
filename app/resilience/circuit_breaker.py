# app/resilience/circuit_breaker.py
"""
Circuit Breaker implementation — CLOSED → OPEN → HALF-OPEN state machine.

Protects external services (LLM providers, DBs) from cascading failures.
When a service trips to OPEN, calls fail immediately without hitting the backend.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Callable

import structlog
from opentelemetry import metrics

log = structlog.get_logger(__name__)
_meter = metrics.get_meter("circuit_breaker")
_cb_state_gauge = _meter.create_gauge(
    "agent.circuit_breaker.state",
    description="Circuit breaker state (0=closed, 1=open, 2=half-open)",
)


class CBState(StrEnum):
    CLOSED = "closed"      # normal operation
    OPEN = "open"          # failing fast
    HALF_OPEN = "half_open"  # testing recovery


@dataclass
class CircuitBreakerConfig:
    failure_threshold: int = 5        # failures in window before OPEN
    recovery_timeout: float = 30.0    # seconds before HALF-OPEN trial
    half_open_max_calls: int = 2      # test calls in HALF-OPEN
    window_size: int = 60             # rolling window in seconds


class CircuitBreaker:
    """Thread-safe (asyncio.Lock) circuit breaker for a named external resource."""

    def __init__(
        self, name: str, config: CircuitBreakerConfig | None = None
    ) -> None:
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CBState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._half_open_calls = 0
        self._lock = asyncio.Lock()

    @property
    def state(self) -> CBState:
        return self._state

    async def call(self, fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Executes fn through the circuit breaker."""
        from app.exceptions.base import CircuitOpenError

        async with self._lock:
            await self._maybe_transition()

            if self._state == CBState.OPEN:
                log.warning("circuit_breaker.open", resource=self.name)
                self._emit_metric()
                raise CircuitOpenError(
                    f"Circuit breaker OPEN for '{self.name}'",
                    detail={"resource": self.name, "state": self._state},
                )

            if self._state == CBState.HALF_OPEN:
                if self._half_open_calls >= self.config.half_open_max_calls:
                    raise CircuitOpenError(
                        f"Circuit breaker HALF-OPEN probe limit for '{self.name}'",
                        detail={"resource": self.name},
                    )
                self._half_open_calls += 1

        try:
            result = await fn(*args, **kwargs)
            await self._on_success()
            return result
        except Exception as exc:
            await self._on_failure()
            raise exc

    async def _maybe_transition(self) -> None:
        """Transitions OPEN → HALF-OPEN if recovery_timeout has elapsed."""
        if self._state == CBState.OPEN:
            elapsed = time.monotonic() - self._last_failure_time
            if elapsed >= self.config.recovery_timeout:
                self._state = CBState.HALF_OPEN
                self._half_open_calls = 0
                log.info("circuit_breaker.half_open", resource=self.name)
                self._emit_metric()

    async def _on_success(self) -> None:
        async with self._lock:
            if self._state == CBState.HALF_OPEN:
                self._state = CBState.CLOSED
                self._failure_count = 0
                log.info("circuit_breaker.closed", resource=self.name)
            elif self._state == CBState.CLOSED:
                self._failure_count = max(0, self._failure_count - 1)
            self._emit_metric()

    async def _on_failure(self) -> None:
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.monotonic()
            if self._failure_count >= self.config.failure_threshold:
                self._state = CBState.OPEN
                log.error(
                    "circuit_breaker.opened",
                    resource=self.name,
                    failures=self._failure_count,
                )
            self._emit_metric()

    def _emit_metric(self) -> None:
        state_value = {"closed": 0, "open": 1, "half_open": 2}[self._state]
        _cb_state_gauge.set(state_value, {"resource": self.name})


class CircuitBreakerRegistry:
    """Global registry of named circuit breakers."""

    def __init__(self) -> None:
        self._breakers: dict[str, CircuitBreaker] = {}

    def get(
        self,
        name: str,
        config: CircuitBreakerConfig | None = None,
    ) -> CircuitBreaker:
        if name not in self._breakers:
            self._breakers[name] = CircuitBreaker(name, config)
        return self._breakers[name]

    def all_states(self) -> dict[str, str]:
        return {name: cb.state for name, cb in self._breakers.items()}


# ── Singleton registry ─────────────────────────────────────────────────────
circuit_breakers = CircuitBreakerRegistry()
