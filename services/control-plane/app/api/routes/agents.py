
from fastapi import APIRouter, HTTPException
from app.mcp.registry import list_tools, get_tool

router = APIRouter()

@router.get("/agents")
async def agents():
    return [
        {"name":"api-change-guardian","lang":"go+py"},
        {"name":"perf-capacity-optimizer","lang":"go"},
        {"name":"security-sentinel","lang":"python"},
        {"name":"cluster-maintenance-concierge","lang":"python"},
    ]

@router.get("/mcp/tools")
async def mcp_tools():
    return list_tools()

@router.post("/mcp/invoke/{tool}")
async def mcp_invoke(tool: str, body: dict):
    try:
        t = get_tool(tool)
    except KeyError:
        raise HTTPException(status_code=404, detail="unknown tool")
    return await t.invoke(**body)
