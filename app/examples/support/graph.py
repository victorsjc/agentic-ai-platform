from langgraph.graph import StateGraph, END
from app.examples.support.models import SupportState
from app.examples.support.agents import SupportOrchestrator, SupportWorker
from app.orchestration.nodes import ReviewNode
from app.core.profiles import ProfileManager
from app.llm.litellm_provider import LiteLLMProvider


def create_support_graph(llm_provider: LiteLLMProvider, profile_manager: ProfileManager):
    """Factory to create the customer support multi-agent graph."""
    
    # 1. Initialize Nodes
    orchestrator = SupportOrchestrator(llm_provider, profile_manager)
    worker = SupportWorker(llm_provider)
    reviewer = ReviewNode(llm_provider)

    # 2. Define the Graph
    workflow = StateGraph(SupportState)

    # 3. Add Nodes
    workflow.add_node("orchestrator", orchestrator)
    workflow.add_node("worker", worker)
    workflow.add_node("reviewer", reviewer)

    # 4. Define Edges (Handoffs & Cycles)
    workflow.set_entry_point("orchestrator")
    
    workflow.add_edge("orchestrator", "worker")
    workflow.add_edge("worker", "reviewer")

    def should_continue(state: SupportState) -> str:
        """Determines if the flow should end or loop back based on review."""
        if state.get("is_reviewed") and state.get("is_approved"):
            return END
        return "worker"

    workflow.add_conditional_edges(
        "reviewer",
        should_continue,
        {END: END, "worker": "worker"}
    )

    return workflow.compile()
