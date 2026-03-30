import os
from fastapi import APIRouter, Depends, HTTPException
from dependency_injector.wiring import Provide, inject
from app.di.container import Container
from app.examples.support.models import SupportTicket, SupportState
from app.examples.support.graph import create_support_graph
from app.core.profiles import ProfileManager, JSONProfileProvider
from app.llm.litellm_provider import LiteLLMProvider


router = APIRouter(prefix="/v1/support", tags=["support"])


@router.post("/run")
@inject
async def run_support_agent(
    ticket: SupportTicket,
    llm_provider: LiteLLMProvider = Depends(Provide[Container.llm_provider])
):
    """Executes the specialized customer support multi-agent workflow."""
    try:
        # 1. Setup Profile Manager (In production, this could be a service in DI)
        config_path = os.path.join(os.path.dirname(__file__), "..", "support", "config.json")
        provider = JSONProfileProvider(config_path)
        profile_manager = ProfileManager(provider)

        # 2. Initialize State
        initial_state = SupportState(
            ticket=ticket,
            profile=None,
            messages=[],
            plan=None,
            result=None,
            is_reviewed=False,
            review_feedback=None,
            metadata={},
            next_step="orchestrator"
        )
        
        # 3. Build and Execute Graph
        graph = create_support_graph(llm_provider, profile_manager)
        
        # 4. Run the graph
        final_state = await graph.ainvoke(initial_state)
        
        return {
            "response": final_state["result"],
            "profile": final_state["profile"].name if final_state["profile"] else None,
            "is_reviewed": final_state["is_reviewed"],
            "feedback": final_state["review_feedback"]
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
