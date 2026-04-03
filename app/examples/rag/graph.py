# app/examples/rag/graph.py
"""LangGraph assembly for the Agentic RAG example."""
from __future__ import annotations

from langgraph.graph import StateGraph, END, START
from app.examples.rag.models import RAGState
from app.examples.rag.nodes import RAGNodes
from app.llm.litellm_provider import LiteLLMProvider


def create_agentic_rag_graph(llm: LiteLLMProvider):
    """
    Constructs a self-correcting RAG graph.
    
    Flow:
    START -> query_generator -> retrieve -> grader -> generate -> END
                                              |
                                              v
                                           rewrite -> retrieve
    """
    nodes = RAGNodes(llm)
    workflow = StateGraph(RAGState)

    # 1. Add Nodes
    workflow.add_node("query_generator", nodes.query_generator)
    workflow.add_node("retrieve", nodes.retriever)
    workflow.add_node("grader", nodes.grader)
    workflow.add_node("rewrite", nodes.rewriter)
    workflow.add_node("generate", nodes.generator)

    # 2. Define Edges and Conditional Logic
    workflow.add_edge(START, "query_generator")
    
    workflow.add_conditional_edges(
        "query_generator",
        lambda x: x["next"],
        {"retrieve": "retrieve", "generate": "generate"}
    )
    
    workflow.add_edge("retrieve", "grader")
    
    def grade_condition(state: RAGState) -> str:
        """Determines if we generate or rewrite based on relevance and attempts."""
        if state["relevance_score"] == "yes":
            return "generate"
        
        # Guard against infinite loops (ASI08)
        if state.get("attempt_count", 0) >= 3:
            return "generate"  # Fallback to generate with what we have
            
        return "rewrite"

    workflow.add_conditional_edges(
        "grader",
        grade_condition,
        {"generate": "generate", "rewrite": "rewrite"}
    )
    
    workflow.add_edge("rewrite", "retrieve")
    workflow.add_edge("generate", END)

    return workflow.compile()
