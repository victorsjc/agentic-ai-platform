# app/resilience/retry.py
"""
Configurable async retry with exponential backoff and jitter.

Every external I/O operation (LLM, DB, KB, Skills) should be wrapped with
with_retry() or the @retry decorator to handle transient failures gracefully.
"""
from __future__ import annotations

import asyncio
import random
from dataclasses import dataclass, field
from typing import Any, Callable, TypeVar

import structlog

from app.exceptions.base import MaxRetriesExceededError

log = structlog.get_logger(__name__)

T = TypeVar("T")


@dataclass
class RetryConfig:
    """Configuration for retry behavior."""

    max_attempts: int = 3
    backoff_base: float = 1.0       # seconds for first retry
    backoff_multiplier: float = 2.0
    backoff_max: float = 30.0       # cap on backoff delay
    jitter: bool = True             # adds ±25% randomness to prevent thundering herd
    retryable_exceptions: tuple = field(
        default_factory=lambda: (
            TimeoutError,
            ConnectionError,
            OSError,
        )
    )

    def wait_time(self, attempt: int) -> float:
        """Returns the computed wait time for the given attempt (0-indexed)."""
        delay = min(
            self.backoff_base * (self.backoff_multiplier ** attempt),
            self.backoff_max,
        )
        if self.jitter:
            delay *= random.uniform(0.75, 1.25)
        return delay


# ── Default configs per resource type ────────────────────────────────────────
LLM_RETRY = RetryConfig(max_attempts=3, backoff_base=1.0, backoff_multiplier=2.0)
DB_RETRY = RetryConfig(max_attempts=5, backoff_base=0.5, backoff_multiplier=1.5)
KB_RETRY = RetryConfig(max_attempts=3, backoff_base=0.5, backoff_multiplier=2.0)


async def with_retry(
    fn: Callable[..., Any],
    *args: Any,
    config: RetryConfig | None = None,
    resource_name: str = "unknown",
    **kwargs: Any,
) -> Any:
    """
    Executes an async callable with configurable retry/backoff.

    Parameters
    ----------
    fn:            Async callable to execute.
    *args:         Positional arguments forwarded to fn.
    config:        RetryConfig (defaults to generic 3-attempt config).
    resource_name: Label for logging and metrics.
    **kwargs:      Keyword arguments forwarded to fn.
    """
    cfg = config or RetryConfig()
    last_exc: Exception | None = None

    for attempt in range(cfg.max_attempts):
        try:
            return await fn(*args, **kwargs)
        except cfg.retryable_exceptions as exc:  # type: ignore[misc]
            last_exc = exc
            wait = cfg.wait_time(attempt)
            log.warning(
                "retry.attempt",
                resource=resource_name,
                attempt=attempt + 1,
                max_attempts=cfg.max_attempts,
                wait_seconds=round(wait, 2),
                error=str(exc),
            )
            if attempt < cfg.max_attempts - 1:
                await asyncio.sleep(wait)
        except Exception:
            raise  # non-retryable exceptions bubble up immediately

    raise MaxRetriesExceededError(
        f"Max retries ({cfg.max_attempts}) exceeded for '{resource_name}'",
        detail={"resource": resource_name, "last_error": str(last_exc)},
    )
