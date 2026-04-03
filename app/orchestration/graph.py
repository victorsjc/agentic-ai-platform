# app/orchestration/graph.py
"""LangGraph state machine construction."""
from __future__ import annotations

from langgraph.graph import StateGraph, END

from app.di.container import Container
from app.orchestration.state import AgentState
from app.orchestration.supervisor import create_supervisor
from app.orchestration.worker import create_worker


def create_agent_graph(container: Container) -> StateGraph:
    """
    Constructs the full multi-agent graph by wiring components from the DI container.
    """
    
    # 1. Fetch dependencies from DI
    llm = container.llm_provider()
    skills = container.skills_manager()
    guardrails = container.guardrail_pipeline()
    
    # 2. Define Workers
    # For a start, let's define two generic workers: 'researcher' and 'coder'
    # In a real app, these would come from config/registry.
    researcher = create_worker(
        llm, skills, "researcher", 
        "You are a specialized researcher. Use tools to find information.",
        guardrails=guardrail_pipeline
    )
    coder = create_worker(
        llm, skills, "coder", 
        "You are a specialized coder. Implement logic and fix bugs.",
        guardrails=guardrail_pipeline
    )
    
    # 3. Define Supervisor
    supervisor = create_supervisor(
        llm, 
        ["researcher", "coder"],
        "You are the supervisor of a multi-agent team. Delegate tasks efficiently.",
        guardrails=guardrail_pipeline
    )
    
    # 4. Build Graph
    workflow = StateGraph(AgentState)
    
    workflow.add_node("supervisor", supervisor)
    workflow.add_node("researcher", researcher)
    workflow.add_node("coder", coder)
    
    # Edges from workers always go back to supervisor
    workflow.add_edge("researcher", "supervisor")
    workflow.add_edge("coder", "supervisor")
    
    # Supervisor uses conditional edges to route
    workflow.add_conditional_edges(
        "supervisor",
        lambda x: x["next"],
        {
            "researcher": "researcher",
            "coder": "coder",
            "__end__": END,
        }
    )
    
    workflow.set_entry_point("supervisor")
    
    return workflow.compile()
