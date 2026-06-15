"""
Order Tools — wrappers around MCP order functions for ADK agents.

These thin wrappers call the FastMCP server tools directly (in-process)
for development. In production, swap with MCPToolset pointing at running servers.
"""
from src.services.mcp_orders import get_order_status, cancel_order, get_invoice

__all__ = ["get_order_status", "cancel_order", "get_invoice"]
