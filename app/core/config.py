# app/core/config.py
"""Pydantic Settings — single source of truth for all configuration."""
from __future__ import annotations

from enum import StrEnum
from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class LogFormat(StrEnum):
    JSON = "json"
    CONSOLE = "console"
    LOGSTASH = "logstash"
    GCLOUD = "gcloud"


class KBBackend(StrEnum):
    JSON = "json"
    CHROMA = "chroma"


class MemoryBackend(StrEnum):
    REDIS = "redis"
    POSTGRES = "postgres"
    FAKEREDIS = "fakeredis"


class GuardrailMode(StrEnum):
    STRICT = "strict"
    PERMISSIVE = "permissive"
    SHADOW = "shadow"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    environment: Environment = Environment.LOCAL
    app_version: str = "1.0.0"
    log_level: str = "INFO"
    log_format: LogFormat = LogFormat.JSON

    # ── API ───────────────────────────────────────────────────────────────────
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # ── LLM ──────────────────────────────────────────────────────────────────
    litellm_model: str = "ollama/llama3.2"
    litellm_base_url: str = "http://ollama:11434"
    openai_api_key: str = ""
    anthropic_api_key: str = ""
    google_api_key: str = ""

    llm_judge_model: str = "ollama/llama3.2"
    llm_judge_threshold: float = 0.7
    llm_system_scope: str = "assistente geral"

    # ── Cost Management ───────────────────────────────────────────────────────
    cost_daily_limit_usd: float = 10.0
    cost_session_limit_usd: float = 1.0
    cost_monthly_limit_usd: float = 100.0

    # ── PostgreSQL ────────────────────────────────────────────────────────────
    postgres_dsn: str = "postgresql://agent:secret@postgres:5432/agentdb"

    # ── Redis ─────────────────────────────────────────────────────────────────
    redis_url: str = "redis://redis:6379/0"

    # ── Knowledge Base ────────────────────────────────────────────────────────
    kb_backend: KBBackend = KBBackend.JSON
    kb_json_path: str = "./data/knowledge_base.json"
    kb_chroma_host: str = "http://chromadb:8000"
    kb_chroma_collection: str = "default"

    # ── Memory ────────────────────────────────────────────────────────────────
    memory_backend: MemoryBackend = MemoryBackend.REDIS

    # ── OTel ──────────────────────────────────────────────────────────────────
    otel_exporter_otlp_endpoint: str = "http://otel-collector:4317"
    otel_service_name: str = "agentic-framework"

    # ── Langfuse ──────────────────────────────────────────────────────────────
    langfuse_host: str = "http://langfuse-server:3000"
    langfuse_basic_auth: str = ""

    # ── Guardrails ────────────────────────────────────────────────────────────
    guardrails_mode: GuardrailMode = GuardrailMode.STRICT
    guardrails_max_input_length: int = 8000
    guardrails_pii_language: str = "pt"
    guardrails_blocked_patterns: list[str] = Field(default_factory=list)

    # ── Security ──────────────────────────────────────────────────────────────
    secret_key: str = "change-me-in-production"
    encryption_key: str = "change-me-32-bytes-exactly-here!!"

    # ── MCP ───────────────────────────────────────────────────────────────────
    mcp_enabled: bool = True
    mcp_server_port: int = 8001

    @field_validator("guardrails_blocked_patterns", mode="before")
    @classmethod
    def parse_patterns(cls, v: str | list) -> list[str]:
        if isinstance(v, str):
            return [p.strip() for p in v.split(",") if p.strip()]
        return v

    @property
    def is_test(self) -> bool:
        return self.environment == Environment.TEST

    @property
    def is_local(self) -> bool:
        return self.environment in (Environment.LOCAL, Environment.TEST)

    @property
    def litellm_provider_config(self) -> dict:
        """Returns kwargs for LiteLLM initialization."""
        config: dict = {"api_base": self.litellm_base_url}
        if self.openai_api_key:
            config["api_key"] = self.openai_api_key
        return config


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
