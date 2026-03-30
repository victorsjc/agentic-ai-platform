# tests/unit/di/test_container.py
"""Unit tests for the DI container wiring."""
import pytest
from app.di.container import Container
from app.core.config import Settings
from app.llm.litellm_provider import LiteLLMProvider
from app.skills.manager import SkillsManager


def test_container_provides_settings():
    container = Container()
    settings = container.config()
    assert isinstance(settings, Settings)


def test_container_provides_llm_provider():
    container = Container()
    provider = container.llm_provider()
    assert isinstance(provider, LiteLLMProvider)
    assert provider.default_model == container.config().litellm_model


def test_container_provides_skills_manager():
    container = Container()
    skills = container.skills_manager()
    assert isinstance(skills, SkillsManager)


def test_container_guardrail_pipeline():
    container = Container()
    pipeline = container.guardrail_pipeline()
    # Check if we have steps
    assert len(pipeline.steps) == 2
