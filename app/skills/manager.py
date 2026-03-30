# app/skills/manager.py
"""Manages both local functions and MCP remote tools as a unified 'Skill' system."""
from __future__ import annotations

from typing import Any, Callable

import structlog
from langchain_core.tools import BaseTool, Tool, StructuredTool

from app.mcp.client import MCPClient

log = structlog.get_logger(__name__)


class SkillsManager:
    """
    Central hub for all tools (Skills) available to the agents.
    
    Supports:
      1. Local function registration (python functions).
      2. MCP tool discovery and mounting.
    """

    def __init__(self, mcp_client: MCPClient | None = None) -> None:
        self._mcp = mcp_client
        self._local_skills: dict[str, BaseTool] = {}

    def register_local(
        self,
        func: Callable,
        name: str | None = None,
        description: str | None = None,
        args_schema: type | None = None,
    ) -> None:
        """Registers a local Python function as a tool."""
        tool_name = name or func.__name__
        
        if args_schema:
            tool = StructuredTool.from_function(
                func=func,
                name=tool_name,
                description=description or func.__doc__ or "",
                args_schema=args_schema,
            )
        else:
            tool = Tool.from_function(
                func=func,
                name=tool_name,
                description=description or func.__doc__ or "",
            )
            
        self._local_skills[tool_name] = tool
        log.info("skill.register.local", name=tool_name)

    async def get_all_tools(self) -> list[BaseTool]:
        """
        Returns a combined list of local and remote (MCP) tools.
        MCP tools are dynamically wrapped into LangChain BaseTool objects.
        """
        tools: list[BaseTool] = list(self._local_skills.values())

        if self._mcp:
            mcp_tools = await self._mcp.list_tools()
            for mt in mcp_tools:
                # Wrap MCP tool execution into a LangChain-compatible tool
                # Note: We closure the server and tool name for the callback
                srv = mt["server"]
                name = mt["name"]
                
                # Define the wrapper execution function
                async def mcp_wrapper(arguments: dict[str, Any], srv=srv, name=name) -> str:
                    result = await self._mcp.call_tool(srv, name, arguments)
                    return str(result)

                # TODO: Parse mt["input_schema"] if we want strict typing in LangChain
                # For now, we use a flexible Tool definition
                tools.append(
                    StructuredTool.from_function(
                        coroutine=mcp_wrapper,
                        name=f"{srv}__{name}",
                        description=mt["description"] or f"MCP tool from server {srv}",
                    )
                )
                log.debug("skill.mount.mcp", server=srv, name=name)

        return tools
