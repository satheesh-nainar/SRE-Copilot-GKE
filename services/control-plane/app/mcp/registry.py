
from typing import Dict
from app.mcp.base import McpTool
from app.mcp import tool_kubectl, tool_http, tool_prometheus

TOOLS: Dict[str, McpTool] = {
    t.name: t for t in [
        tool_kubectl.TOOL,
        tool_http.TOOL,
        tool_prometheus.TOOL,
    ]
}

def list_tools():
    return [
        {"name": n, "description": t.description, "params_schema": t.params_schema}
        for n, t in TOOLS.items()
    ]

def get_tool(name: str) -> McpTool:
    if name not in TOOLS:
        raise KeyError(f"Unknown MCP tool: {name}")
    return TOOLS[name]
