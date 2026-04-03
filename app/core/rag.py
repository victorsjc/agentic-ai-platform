# app/core/rag.py
"""Core RAG interfaces and base components for agentic retrieval."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, List, Optional
from pydantic import BaseModel, Field


class Document(BaseModel):
    """Simple document representation."""
    page_content: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class BaseRetriever(ABC):
    """Abstract base for retrieval systems."""
    @abstractmethod
    async def retrieve(self, query: str, **kwargs) -> List[Document]:
        """Retrieve relevant documents for a query."""
        pass


class RelevanceScore(BaseModel):
    """Structure for document relevance grading."""
    binary_score: str = Field(description="Relevance score: 'yes' if relevant, or 'no' if not relevant")
    explanation: Optional[str] = Field(None, description="Reason for the score")


class BaseGrader(ABC):
    """Abstract base for LLM-based grading of RAG components."""
    @abstractmethod
    async def grade_relevance(self, question: str, document: str) -> RelevanceScore:
        """Grades if a document is relevant to a question."""
        pass

    @abstractmethod
    async def grade_fidelity(self, question: str, context: str, answer: str) -> bool:
        """Grades if an answer is faithful to the provided context (no hallucination)."""
        pass
