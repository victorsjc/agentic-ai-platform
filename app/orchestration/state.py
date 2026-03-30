# app/orchestration/state.py
"""LangGraph state definition for the multi-agent system."""
from __future__ import annotations

from typing import Annotated, Sequence, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class AgentState(TypedDict):
    """
    Global state shared between supervisor and workers.
    
    Attributes:
      messages:   Full conversation history.
      next:       The name of the next worker to call (set by supervisor).
      context:    Static session context (tenant_id, user_id, etc.).
      artifacts:  Shared data/files produced by workers.
    """
    messages: Annotated[Sequence[BaseMessage], add_messages]
    next: str
    context: dict
    artifacts: dict
