
import requests, os
from typing import Dict, Any
from app.mcp.base import McpTool

PROM = os.getenv("PROM_URL", "http://sre-copilot-kube-prometheus-stack-prometheus:9090")

class PrometheusTool(McpTool):
    name = "prometheus"
    description = "Query Prometheus (instant/range)"
    params_schema = {
        "type":"object",
        "properties":{
            "query":{"type":"string"},
            "start":{"type":"string"},
            "end":{"type":"string"},
            "step":{"type":"string"}
        },
        "required":["query"]
    }
    async def invoke(self, **k) -> Dict[str, Any]:
        q=k["query"]; start=k.get("start"); end=k.get("end"); step=k.get("step")
        if start and end and step:
            r = requests.get(f"{PROM}/api/v1/query_range", params={"query":q, "start":start, "end":end, "step":step})
        else:
            r = requests.get(f"{PROM}/api/v1/query", params={"query":q})
        r.raise_for_status()
        return r.json()

TOOL = PrometheusTool()
