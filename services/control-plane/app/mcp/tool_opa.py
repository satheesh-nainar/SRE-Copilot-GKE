
from typing import Dict, Any
from app.mcp.base import McpTool
from kubernetes import client, config

class OpaTool(McpTool):
    name = "gatekeeper"
    description = "List Gatekeeper constraints and their violations"
    params_schema = {"type":"object","properties":{}}
    async def invoke(self, **k) -> Dict[str, Any]:
        try: config.load_incluster_config()
        except Exception: config.load_kube_config()
        dyn = client.DynamicClient(client.ApiClient())
        cons = []
        for gvk in [
            ("constraints.gatekeeper.sh","v1beta1","k8srequiredlabels"),
            ("constraints.gatekeeper.sh","v1beta1","k8suniqueingresshost"),
        ]:
            try:
                rsrc = dyn.resources.get(api_version=f"{gvk[0]}/{gvk[1]}", plural=gvk[2])
                for c in rsrc.get().items:
                    violations = getattr(getattr(c, "status", None), "violations", [])
                    cons.append({"kind": c.kind, "name": c.metadata.name, "violations": violations})
            except Exception:
                continue
        return {"constraints": cons}

TOOL = OpaTool()
