# app/mcp/client.py
"""MCP Client implementation for connecting to external tool servers."""
from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from typing import Any, Sequence

import structlog
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

log = structlog.get_logger(__name__)


class MCPClient:
    """
    Client for Model Context Protocol (MCP) servers.
    
    Handles connection lifecycle and tool execution across multiple servers.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, ClientSession] = {}
        self._exit_stack = AsyncExitStack()

    async def connect_stdio(
        self,
        name: str,
        command: str,
        args: Sequence[str] | None = None,
        env: dict[str, str] | None = None,
    ) -> None:
        """Connects to an MCP server via stdio (child process)."""
        params = StdioServerParameters(
            command=command,
            args=list(args) if args else [],
            env=env,
        )

        log.info("mcp.connect.stdio", server=name, command=command)

        # Using the async context manager to manage both read/write streams
        read, write = await self._exit_stack.enter_async_context(stdio_client(params))
        session = await self._exit_stack.enter_async_context(ClientSession(read, write))
        
        await session.initialize()
        self._sessions[name] = session
        
        log.info("mcp.connected", server=name)

    async def list_tools(self, server: str | None = None) -> list[dict[str, Any]]:
        """Lists available tools from one or all connected servers."""
        all_tools = []
        
        target_servers = [server] if server else self._sessions.keys()
        
        for srv_name in target_servers:
            session = self._sessions.get(srv_name)
            if not session:
                continue
            
            result = await session.list_tools()
            for tool in result.tools:
                all_tools.append({
                    "server": srv_name,
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.inputSchema,
                })
        
        return all_tools

    async def call_tool(
        self,
        server: str,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> Any:
        """Executes a tool on a specific MCP server."""
        session = self._sessions.get(server)
        if not session:
            raise ValueError(f"MCP server '{server}' not connected")

        log.info("mcp.call_tool", server=server, tool=name)

        result = await session.call_tool(name, arguments or {})
        
        # MCP results can be multi-part (text, image, etc.)
        # We usually care about the text content for the LLM
        return result.content

    async def disconnect_all(self) -> None:
        """Gracefully closes all MCP connections."""
        await self._exit_stack.aclose()
        self._sessions.clear()
        log.info("mcp.disconnected_all")
