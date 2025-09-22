
from typing import Dict, Any
from app.mcp.base import McpTool
from google.cloud import artifactregistry_v1 as ar

class ArtifactRegistryTool(McpTool):
    name = "artifact_registry"
    description = "List images/tags in GAR"
    params_schema = {"type":"object","properties":{"project":{"type":"string"},"location":{"type":"string"},"repository":{"type":"string"}},"required":["project","location","repository"]}
    async def invoke(self, **k) -> Dict[str, Any]:
        client = ar.ArtifactRegistryClient()
        parent = f"projects/{k['project']}/locations/{k['location']}/repositories/{k['repository']}"
        imgs = client.list_docker_images(parent=parent)
        return {"images":[{"name":i.name, "tags": list(i.tags)} for i in imgs]}

TOOL = ArtifactRegistryTool()
