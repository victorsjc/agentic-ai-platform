# app/skills/manager.py
"""Manages both local functions and MCP remote tools as a unified 'Skill' system."""
from __future__ import annotations

from typing import Any, Callable

import structlog
from langchain_core.tools import BaseTool, Tool, StructuredTool

from app.guardrails.pipeline import GuardrailPipeline
from app.mcp.client import MCPClient

log = structlog.get_logger(__name__)


class SkillsManager:
    """
    Central hub for all tools (Skills) available to the agents.
    
    Supports:
      1. Local function registration (python functions).
      2. MCP tool discovery and mounting.
    """

    def __init__(
        self, 
        mcp_client: MCPClient | None = None,
        guardrail_pipeline: GuardrailPipeline | None = None
    ) -> None:
        self._mcp = mcp_client
        self._guardrails = guardrail_pipeline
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
        Returns a combined list of local and remote (MCP) tools,
        all wrapped in a security guardrail layer.
        """
        raw_tools: list[BaseTool] = list(self._local_skills.values())

        if self._mcp:
            mcp_tools = await self._mcp.list_tools()
            for mt in mcp_tools:
                srv = mt["server"]
                name = mt["name"]
                
                async def mcp_wrapper(arguments: dict[str, Any], srv=srv, name=name) -> str:
                    result = await self._mcp.call_tool(srv, name, arguments)
                    return str(result)

                raw_tools.append(
                    StructuredTool.from_function(
                        coroutine=mcp_wrapper,
                        name=f"{srv}__{name}",
                        description=mt["description"] or f"MCP tool from server {srv}",
                    )
                )

        # Wrap everything in guardrails if enabled
        if not self._guardrails:
            return raw_tools

        guarded_tools = []
        for tool in raw_tools:
            async def guarded_call(*args, **kwargs):
                # Run tool guardrail (ASI02)
                # context is passed via tool kwargs or thread-local in real apps
                # Here we assume context can be partially reconstructed or passed.
                res = await self._guardrails.check_tool_call(
                    tool.name, kwargs, context={}
                )
                if not res.passed:
                    return f"SECURITY BLOCK: {res.reason}"
                
                return await tool.ainvoke(*args, **kwargs)

            guarded_tools.append(
                StructuredTool.from_function(
                    coroutine=guarded_call,
                    name=tool.name,
                    description=tool.description,
                )
            )
            
        return guarded_tools
