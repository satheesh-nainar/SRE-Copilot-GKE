
import subprocess
from typing import Dict, Any
from app.mcp.base import McpTool

class KubectlDryRunTool(McpTool):
    name = "kubectl.dryrun"
    description = "kubectl --dry-run=server apply for a manifest string"
    params_schema = {
        "type":"object",
        "properties": {"manifest": {"type":"string"}},
        "required": ["manifest"]
    }
    async def invoke(self, **kwargs) -> Dict[str, Any]:
        manifest = kwargs["manifest"].encode()
        p = subprocess.run(["kubectl","apply","--dry-run=server","-f","-"], input=manifest, capture_output=True)
        return {"code": p.returncode, "stdout": p.stdout.decode(), "stderr": p.stderr.decode()}

TOOL = KubectlDryRunTool()
