# app/examples/rag/nodes.py
"""Implementation of Agentic RAG nodes."""
from __future__ import annotations

import json
from typing import Any, Dict, List, Literal

from langchain_core.messages import HumanMessage, AIMessage, ToolMessage
from app.core.rag import Document
from app.examples.rag.models import RAGState
from app.llm.litellm_provider import LiteLLMProvider


class RAGNodes:
    """Namespace for RAG-specific nodes."""

    def __init__(self, llm: LiteLLMProvider):
        self.llm = llm

    async def query_generator(self, state: RAGState) -> Dict[str, Any]:
        """Initial node: Decides if retrieval is needed or answers directly."""
        # Simple implementation: always try to retrieve if it's the first step
        if not state.get("documents"):
            return {"next": "retrieve"}
        return {"next": "generate"}

    async def retriever(self, state: RAGState) -> Dict[str, Any]:
        """Calls the retrieval system (simulated here for the example)."""
        query = state["messages"][-1].content
        # Simulated retrieval logic
        docs = [
            Document(page_content=f"Result for {query}: Knowledge base info subset A.", metadata={"source": "kb"}),
            Document(page_content=f"Result for {query}: Knowledge base info subset B.", metadata={"source": "kb"})
        ]
        return {"documents": docs, "attempt_count": state.get("attempt_count", 0) + 1}

    async def grader(self, state: RAGState) -> Dict[str, Any]:
        """Grades document relevance to the original question."""
        question = state["messages"][0].content
        context = "\n".join([d.page_content for d in state["documents"]])
        
        prompt = f"""You are a grader assessing relevance of retrieved documents to a user question.
User question: {question}
Retrieved context: {context}

Is the context relevant and sufficient to answer the question?
Return JSON: {{"relevance": "yes" | "no", "reason": "..."}}
"""
        resp = await self.llm.complete(
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(resp["choices"][0]["message"]["content"])
        relevance = result.get("relevance", "no")
        
        return {"relevance_score": relevance, "next": "generate" if relevance == "yes" else "rewrite"}

    async def rewriter(self, state: RAGState) -> Dict[str, Any]:
        """Rewrites the question for better retrieval if first attempt failed."""
        question = state["messages"][0].content
        prompt = f"Optimize the following question for search/retrieval: '{question}'"
        
        resp = await self.llm.complete(
            messages=[{"role": "user", "content": prompt}]
        )
        
        optimized_query = resp["choices"][0]["message"]["content"]
        # Add the optimized query to messages so the next retriever call uses it
        return {
            "messages": [HumanMessage(content=optimized_query)],
            "next": "retrieve"
        }

    async def generator(self, state: RAGState) -> Dict[str, Any]:
        """Generates the final answer using retrieved context."""
        question = state["messages"][0].content
        context = "\n".join([d.page_content for d in state["documents"]])
        
        prompt = f"""Answer the question based ONLY on the context below.
Context: {context}
Question: {question}
"""
        resp = await self.llm.complete(
            messages=[{"role": "user", "content": prompt}]
        )
        
        return {"result": resp["choices"][0]["message"]["content"], "next": "__end__"}
