# app/api/routers/control.py
"""Control Plane Router — manages framework runtime resources."""
from __future__ import annotations

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Body

from app.di.container import Container
from app.mcp.client import MCPClient

router = APIRouter(prefix="/v1/control", tags=["control"])


@router.get("/mcp")
@inject
async def list_mcp_servers(
    mcp: MCPClient = Depends(Provide[Container.mcp_client]),
):
    """Lists all connected MCP servers and their available tools."""
    tools = await mcp.list_tools()
    return {"servers": list(mcp._sessions.keys()), "tools": tools}


@router.post("/mcp/connect")
@inject
async def connect_mcp_server(
    name: str = Body(...),
    command: str = Body(...),
    args: list[str] = Body(default=[]),
    mcp: MCPClient = Depends(Provide[Container.mcp_client]),
):
    """Connects to a new MCP server via stdio."""
    await mcp.connect_stdio(name, command, args)
    return {"status": "connected", "server": name}


@router.get("/budget")
@inject
async def get_budget_status(
    container: Container = Depends(Provide[Container]),
):
    """Returns the current budget configuration."""
    config = container.budget_config()
    return {
        "daily_limit_usd": config.daily_limit_usd,
        "session_limit_usd": config.session_limit_usd,
        "monthly_limit_usd": config.monthly_limit_usd,
    }
