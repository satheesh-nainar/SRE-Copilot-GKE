
from typing import Dict, Any
from app.mcp.base import McpTool
from google.cloud.container_v1 import ClusterManagerClient

class GkeTool(McpTool):
    name = "gke"
    description = "Query GKE clusters/nodepools and versions via ADC"
    params_schema = {"type":"object","properties":{"project":{"type":"string"},"location":{"type":"string"},"cluster":{"type":"string"},"op":{"type":"string","enum":["list_versions","list_nodepools"]}},"required":["project","location","cluster","op"]}
    async def invoke(self, **k) -> Dict[str, Any]:
        client = ClusterManagerClient()
        parent = f"projects/{k['project']}/locations/{k['location']}/clusters/{k['cluster']}"
        if k["op"]=="list_versions":
            loc = f"projects/{k['project']}/locations/{k['location']}"
            res = client.get_server_config(name=loc)
            return {"validMasterVersions": list(res.valid_master_versions), "validNodeVersions": list(res.valid_node_versions)}
        if k["op"]=="list_nodepools":
            pools = client.list_node_pools(parent=parent)
            return {"nodePools":[{"name":p.name, "version":p.version, "autoscaling":bool(p.autoscaling)} for p in pools.node_pools]}
        raise ValueError("bad op")

TOOL = GkeTool()
