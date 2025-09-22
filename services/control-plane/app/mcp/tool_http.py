
import requests
from typing import Dict, Any
from app.mcp.base import McpTool

class HttpTool(McpTool):
    name = "http"
    description = "Generic HTTP/OpenAPI caller (best-effort)"
    params_schema = {"type":"object","properties":{"method":{"type":"string"},"url":{"type":"string"},"headers":{"type":"object"},"json":{"type":"object"}},"required":["method","url"]}
    async def invoke(self, **k) -> Dict[str, Any]:
        r = requests.request(k["method"], k["url"], headers=k.get("headers"), json=k.get("json"))
        return {"status": r.status_code, "headers": dict(r.headers), "body": r.text[:10000]}

TOOL = HttpTool()
