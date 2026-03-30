# app/api/routers/v1.py
"""V1 API Router — handles agent execution requests."""
from __future__ import annotations

from typing import Any

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import HumanMessage
from pydantic import BaseModel

from app.di.container import Container
from app.orchestration.graph import create_agent_graph

router = APIRouter(prefix="/v1/agent", tags=["agent"])


class AgentRequest(BaseModel):
    """Request schema for agent execution."""
    message: str
    session_id: str = "default"
    tenant_id: str = "default"
    context: dict[str, Any] = {}


class AgentResponse(BaseModel):
    """Response schema for agent execution."""
    content: str
    messages: list[dict[str, Any]]
    session_id: str


@router.post("/run", response_model=AgentResponse)
@inject
async def run_agent(
    request: AgentRequest,
    container: Container = Depends(Provide[Container]),
) -> Any:
    """
    Executes the multi-agent graph for a given user message.
    """
    try:
        # 1. Initialize the graph (compiled from DI components)
        graph = create_agent_graph(container)
        
        # 2. Prepare initial state
        inputs = {
            "messages": [HumanMessage(content=request.message)],
            "context": {
                "session_id": request.session_id,
                "tenant_id": request.tenant_id,
                **request.context,
            },
            "artifacts": {},
        }
        
        # 3. Execute Graph
        # We use astream or ainvoke. Here ainvoke for simplicity.
        result = await graph.ainvoke(inputs)
        
        # 4. Format response
        messages = []
        for m in result["messages"]:
            role = "user"
            if m.type == "ai": role = "assistant"
            elif m.type == "system": role = "system"
            messages.append({"role": role, "content": m.content})
            
        last_message = result["messages"][-1].content
        
        return AgentResponse(
            content=last_message,
            messages=messages,
            session_id=request.session_id,
        )
        
    except Exception as exc:
        import structlog
        log = structlog.get_logger(__name__)
        log.exception("api.agent.run_failed", error=str(exc))
        raise HTTPException(status_code=500, detail=str(exc))
