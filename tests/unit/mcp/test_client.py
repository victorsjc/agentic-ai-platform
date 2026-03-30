# tests/unit/mcp/test_client.py
"""Unit tests for the MCP client (logic only, no live connections)."""
import pytest
from unittest.mock import AsyncMock, patch
from app.mcp.client import MCPClient


@pytest.mark.asyncio
async def test_mcp_client_init():
    client = MCPClient()
    assert client._sessions == {}


@pytest.mark.asyncio
async def test_mcp_client_disconnect_all():
    client = MCPClient()
    # Mock the exit stack
    client._exit_stack = AsyncMock()
    await client.disconnect_all()
    client._exit_stack.aclose.assert_awaited_once()
    assert client._sessions == {}
