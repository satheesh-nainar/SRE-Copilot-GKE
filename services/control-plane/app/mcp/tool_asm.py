
from typing import Dict, Any
from app.mcp.base import McpTool
from kubernetes import client, config

class AsmTool(McpTool):
    name = "asm"
    description = "Anthos Service Mesh / Istio CRDs: list VirtualService/DestinationRule"
    params_schema = {"type":"object","properties":{"namespace":{"type":"string"}},"required":[]}
    async def invoke(self, **k) -> Dict[str, Any]:
        try: config.load_incluster_config()
        except Exception: config.load_kube_config()
        dyn = client.DynamicClient(client.ApiClient())
        ns = k.get("namespace")
        out = {}
        for plural in ["virtualservices","destinationrules"]:
            try:
                rsrc = dyn.resources.get(api_version="networking.istio.io/v1beta1", plural=plural)
                res = rsrc.get(namespace=ns) if ns else rsrc.get()
                out[plural] = [i.metadata.name for i in res.items]
            except Exception:
                out[plural] = []
        return out

TOOL = AsmTool()
