from typing import Any, Dict
import os, asyncio
from kubernetes import client, config
from .hpa_vpa import PatchAction

class KubeClient:
    def __init__(self, in_cluster: bool = True):
        if in_cluster:
            config.load_incluster_config()
        else:
            config.load_kube_config()
        self.apps = client.AppsV1Api()
        self.autoscaling = client.AutoscalingV2Api()
        self.core = client.CoreV1Api()
        self.custom = client.CustomObjectsApi()

    async def apply_action(self, action: PatchAction):
        # NOTE: In production, add retries and conflict handling (resourceVersion)
        kind = action.kind
        patch = action.patch
        target = action.target  # "ns/name"
        ns, name = target.split("/", 1)
        if kind == "PatchRequestsLimits":
            # patch deployment containers
            body = {"spec": {"template": {"spec": {"containers": patch["containers"]}}}}
            if patch.get("kind", "Deployment") == "StatefulSet":
                await asyncio.get_event_loop().run_in_executor(None, self.apps.patch_namespaced_stateful_set, name, ns, body)
            else:
                await asyncio.get_event_loop().run_in_executor(None, self.apps.patch_namespaced_deployment, name, ns, body)
        elif kind == "ApplyHPA":
            await asyncio.get_event_loop().run_in_executor(None, self.autoscaling.replace_namespaced_horizontal_pod_autoscaler, name, ns, patch)
        elif kind == "PatchVPA":
            group = "autoscaling.k8s.io"
            version = "v1"
            plural = "verticalpodautoscalers"
            await asyncio.get_event_loop().run_in_executor(None, self.custom.patch_namespaced_custom_object, group, version, ns, plural, name, patch)
        elif kind == "PVCResizePlan":
            # Patch PVC size
            body = {"spec": {"resources": {"requests": {"storage": patch["new_size"]}}}}
            await asyncio.get_event_loop().run_in_executor(None, self.core.patch_namespaced_persistent_volume_claim, name, ns, body)
        elif kind == "NewPVCWithCopyJob":
            # Create PVC and Job
            await asyncio.get_event_loop().run_in_executor(None, self.core.create_namespaced_persistent_volume_claim, ns, patch["pvc"])
            batch = client.BatchV1Api()
            await asyncio.get_event_loop().run_in_executor(None, batch.create_namespaced_job, ns, patch["job"])
        elif kind == "VirtualServiceCanary":
            # Istio VirtualService patch
            group="networking.istio.io"; version="v1beta1"; plural="virtualservices"
            await asyncio.get_event_loop().run_in_executor(None, self.custom.patch_namespaced_custom_object, group, version, ns, plural, name, patch)
        else:
            raise ValueError(f"Unknown action kind: {kind}")
