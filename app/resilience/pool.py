# app/resilience/pool.py
"""
AsyncPool — concurrency limiter per (tenant_id, resource_type).

Prevents a single tenant from flooding LLM or DB resources and causing
latency spikes for other tenants. Uses asyncio.Semaphore per key.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Callable

import structlog

log = structlog.get_logger(__name__)


@dataclass
class PoolConfig:
    """Concurrency limits per resource type."""

    llm_per_tenant: int = 5       # concurrent LLM calls per tenant
    db_per_tenant: int = 10       # concurrent DB calls per tenant
    kb_per_tenant: int = 5        # concurrent KB calls per tenant
    skill_per_tenant: int = 8     # concurrent skill calls per tenant
    global_llm: int = 50          # total LLM calls across all tenants


class AsyncPool:
    """
    Manages asyncio.Semaphore instances per (tenant_id, resource_type).
    Semaphores are created on-demand and reused across requests.
    """

    def __init__(self, config: PoolConfig | None = None) -> None:
        self._config = config or PoolConfig()
        self._semaphores: dict[str, asyncio.Semaphore] = {}
        self._global_llm = asyncio.Semaphore(self._config.global_llm)

    def _key(self, tenant_id: str, resource: str) -> str:
        return f"{tenant_id}:{resource}"

    def _limit_for(self, resource: str) -> int:
        limits = {
            "llm": self._config.llm_per_tenant,
            "db": self._config.db_per_tenant,
            "kb": self._config.kb_per_tenant,
            "skill": self._config.skill_per_tenant,
        }
        return limits.get(resource, 10)

    def _get_semaphore(self, tenant_id: str, resource: str) -> asyncio.Semaphore:
        key = self._key(tenant_id, resource)
        if key not in self._semaphores:
            self._semaphores[key] = asyncio.Semaphore(self._limit_for(resource))
        return self._semaphores[key]

    async def run(
        self,
        fn: Callable[..., Any],
        *args: Any,
        tenant_id: str,
        resource: str,
        **kwargs: Any,
    ) -> Any:
        """
        Executes fn under the tenant+resource semaphore.
        LLM calls also acquire the global semaphore.
        """
        sem = self._get_semaphore(tenant_id, resource)

        if resource == "llm":
            async with self._global_llm:
                async with sem:
                    log.debug(
                        "pool.acquire",
                        tenant_id=tenant_id,
                        resource=resource,
                    )
                    return await fn(*args, **kwargs)
        else:
            async with sem:
                return await fn(*args, **kwargs)

    def stats(self) -> dict[str, int]:
        """Returns current semaphore counts (for health endpoint)."""
        return {
            key: sem._value  # type: ignore[attr-defined]
            for key, sem in self._semaphores.items()
        }
