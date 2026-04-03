# app/di/container.py
"""Central Dependency Injection container for the entire platform."""
from __future__ import annotations

from dependency_injector import containers, providers

from app.core.config import get_settings
from app.cost.budget import BudgetConfig, BudgetEnforcer
from app.cost.estimator import TokenEstimator
from app.guardrails.deterministic import DeterministicGuardrail
from app.guardrails.owasp import InjectionGuardStep, ToolGuardStep, CommunicationGuardStep
from app.guardrails.pii import PIIGuardrail
from app.guardrails.pipeline import GuardrailPipeline
from app.llm.litellm_provider import LiteLLMProvider
from app.mcp.client import MCPClient
from app.skills.manager import SkillsManager


class Container(containers.DeclarativeContainer):
    """
    Main DI container. Handles life-cycle of all core services.
    
    Wiring: app.api.main, app.orchestration.*, etc.
    """

    config = providers.Singleton(get_settings)

    # ── Infrastructure ────────────────────────────────────────────────────────
    mcp_client = providers.Singleton(MCPClient)
    redis_client = providers.Object(None)  # Placeholder

    # ── Cost Management ───────────────────────────────────────────────────────
    budget_config = providers.Singleton(
        BudgetConfig,
        daily_limit_usd=config.provided.cost_daily_limit_usd,
        session_limit_usd=config.provided.cost_session_limit_usd,
        monthly_limit_usd=config.provided.cost_monthly_limit_usd,
    )

    token_estimator = providers.Singleton(TokenEstimator)

    budget_enforcer = providers.Singleton(
        BudgetEnforcer,
        redis_client=redis_client,
        config=budget_config,
    )

    # ── LLM ──────────────────────────────────────────────────────────────────
    llm_provider = providers.Singleton(
        LiteLLMProvider,
        default_model=config.provided.litellm_model,
        api_base=config.provided.litellm_base_url,
        cost_estimator=token_estimator,
        budget_enforcer=budget_enforcer,
    )

    # ── Guardrails ────────────────────────────────────────────────────────────
    deterministic_guardrail = providers.Factory(
        DeterministicGuardrail,
        config=providers.Dict(
            max_input_length=config.provided.guardrails_max_input_length,
            blocked_patterns=config.provided.guardrails_blocked_patterns,
        ),
    )

    pii_guardrail = providers.Factory(
        PIIGuardrail,
        language=config.provided.guardrails_pii_language,
    )

    owasp_injection = providers.Factory(InjectionGuardStep)
    owasp_tool = providers.Factory(ToolGuardStep)
    owasp_communication = providers.Factory(CommunicationGuardStep)

    guardrail_pipeline = providers.Singleton(
        GuardrailPipeline,
        steps=providers.List(
            deterministic_guardrail,
            owasp_injection,
            owasp_tool,
            owasp_communication,
            pii_guardrail,
        ),
        mode=config.provided.guardrails_mode,
    )

    # ── Skills ────────────────────────────────────────────────────────────────
    skills_manager = providers.Singleton(
        SkillsManager,
        mcp_client=mcp_client,
        guardrail_pipeline=guardrail_pipeline,
    )
