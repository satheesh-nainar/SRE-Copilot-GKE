
import os
from typing import Any, Dict
from app.mcp.base import McpTool
from kubernetes import client, config

from app.db.db import SessionLocal
from app.db.models import Approval

ALLOWED_NAMESPACES = set(os.getenv("MCP_K8S_NAMESPACES", "agent-system,boutique").split(","))

class K8sTool(McpTool):
    name = "k8s"
    description = "Kubernetes CRUD via server-side apply/patch; requires approval_id for write ops."
    params_schema = {
        "type": "object",
        "properties": {
            "verb": {"type": "string", "enum": ["get","list","apply","patch","delete","create_job"]},
            "group": {"type": "string"},
            "version": {"type": "string"},
            "plural": {"type": "string"},
            "namespace": {"type": "string"},
            "name": {"type": "string"},
            "body": {"type": "object"},
            "approval_id": {"type": "string"},
            "image": {"type": "string"},
            "serviceAccountName": {"type": "string"},
            "command": {"type": "array", "items": {"type":"string"}}
        },
        "required": ["verb"],
    }

    async def invoke(self, **kwargs) -> Dict[str, Any]:
        verb = kwargs.get("verb")
        namespace = kwargs.get("namespace")
        if namespace and namespace not in ALLOWED_NAMESPACES:
            raise PermissionError(f"namespace {namespace} not allowed")

        try:
            config.load_incluster_config()
        except Exception:
            config.load_kube_config()

        if verb in {"apply","patch","delete","create_job"}:
            approval_id = kwargs.get("approval_id")
            if not approval_id:
                raise PermissionError("approval_id required for mutating operations")
            with SessionLocal() as db:
                ok = db.query(Approval).filter(Approval.id==approval_id, Approval.approved==True).first()
                if not ok:
                    raise PermissionError("approval not found or not approved")

        if verb == "create_job":
            return await self._create_job(kwargs)

        dyn = client.DynamicClient(client.ApiClient())
        group = kwargs.get("group", "")
        version = kwargs.get("version", "v1")
        plural = kwargs.get("plural")
        name = kwargs.get("name")
        body = kwargs.get("body")
        rsrc = dyn.resources.get(api_version=f"{group}/{version}" if group else version, plural=plural)

        if verb == "get":
            obj = rsrc.get(name=name, namespace=namespace) if namespace else rsrc.get(name=name)
            return {"object": obj.to_dict()}
        if verb == "list":
            obj = rsrc.get(namespace=namespace) if namespace else rsrc.get()
            return {"items": obj.to_dict().get('items', [])}
        if verb == "apply":
            obj = rsrc.apply(body, field_manager="sre-copilot", namespace=namespace)
            return {"applied": obj.to_dict()}
        if verb == "patch":
            obj = rsrc.patch(name=name, namespace=namespace, body=body)
            return {"patched": obj.to_dict()}
        if verb == "delete":
            obj = rsrc.delete(name=name, namespace=namespace)
            return {"deleted": True, "status": str(obj.status) if obj else "ok"}
        raise ValueError(f"unsupported verb: {verb}")

    async def _create_job(self, kwargs: Dict[str, Any]) -> Dict[str, Any]:
        ns = kwargs.get("namespace") or "agent-system"
        image = kwargs.get("image")
        name = kwargs.get("name", "apply-job")
        sa = kwargs.get("serviceAccountName")
        cmd = kwargs.get("command", ["/bin/sh","-c","echo hello"])
        if not (image and sa):
            raise ValueError("image and serviceAccountName are required for create_job")
        batch = client.BatchV1Api()
        manifest = {
          "apiVersion":"batch/v1","kind":"Job","metadata":{"name":name, "namespace":ns},
          "spec":{
            "backoffLimit":0,
            "template":{
              "metadata":{"labels":{"app":"apply-job","copilot":"true"}},
              "spec":{
                "serviceAccountName": sa,
                "restartPolicy":"Never",
                "containers":[{"name":"runner","image":image,"command":cmd}]
              }
            }
          }
        }
        batch.create_namespaced_job(ns, manifest)
        return {"created": True, "job": name}

TOOL = K8sTool()
