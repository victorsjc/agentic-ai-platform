# app/examples/rag/state.py
"""Specialized state for Agentic RAG workflows."""
from __future__ import annotations

from typing import List, Optional
from app.orchestration.state import AgentState
from app.core.rag import Document


class RAGState(AgentState):
    """
    Extends AgentState with RAG-specific fields.
    
    Attributes:
        documents: List of retrieved documents.
        relevance_score: 'yes' if current documents are relevant, 'no' otherwise.
        attempt_count: Number of retrieval/rewrite cycles performed.
    """
    documents: List[Document]
    relevance_score: Optional[str]
    attempt_count: int
