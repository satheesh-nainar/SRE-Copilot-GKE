from typing import List, Dict, Optional
import math
from .models import WorkloadSummary, Plan, PatchAction, PlanMeta
from .config import Settings
from .prom import PromClient

async def recommend_for_workload(prom: PromClient, kube, namespace: str, workload: str, settings: Settings) -> Plan:
    # In a real system, we would fetch actual workload details via K8s API.
    # Here, we assume Deployment with a single container primarily, and produce a conservative plan.
    # You can extend by reading actual pod spec via kube.apps.read_namespaced_deployment().
    # Compute recommendations: requests/limits right-size + HPA spec.
    # For simplicity, use recent cpu_p95 vs requests to scale.
    # (In production, call analyze_workloads and filter for this workload to reuse logic)
    meta = PlanMeta(risk="MEDIUM", rationale="Conservative right-sizing with HPA @ target CPU {0}%".format(settings.target_cpu_utilization))
    actions: List[PatchAction] = []

    # Right-size patch (example values; caller should pass real measurements)
    containers = [{
        "name": "server",
        "resources": {
            "requests": {"cpu": "200m", "memory": "256Mi"},
            "limits": {"cpu": "800m", "memory": "512Mi"}
        }
    }]
    actions.append(PatchAction(kind="PatchRequestsLimits", target=f"{namespace}/{workload}", patch={"containers": containers}))

    # HPA spec aligned to v2
    target_value = settings.target_cpu_utilization
    hpa = {
        "apiVersion": "autoscaling/v2",
        "kind": "HorizontalPodAutoscaler",
        "metadata": {"name": workload, "namespace": namespace},
        "spec": {
            "scaleTargetRef": {"apiVersion":"apps/v1", "kind":"Deployment", "name": workload},
            "minReplicas": max(2, settings.min_replicas),
            "maxReplicas": settings.max_replicas_default,
            "metrics": [{
                "type": "Resource",
                "resource": {"name":"cpu", "target": {"type":"Utilization","averageUtilization": target_value}}
            }],
            "behavior": {
                "scaleUp": {"stabilizationWindowSeconds": 60, "policies":[{"type":"Percent","value":100,"periodSeconds":60}]},
                "scaleDown": {"stabilizationWindowSeconds": 300, "policies":[{"type":"Percent","value":50,"periodSeconds":60}]}
            }
        }
    }
    actions.append(PatchAction(kind="ApplyHPA", target=f"{namespace}/{workload}", patch=hpa, preview="Apply/replace HPA with target CPU utilization"))

    # Optional VPA (recommendation mode)
    vpa_patch = {
        "apiVersion":"autoscaling.k8s.io/v1",
        "kind":"VerticalPodAutoscaler",
        "metadata":{"name":workload,"namespace":namespace},
        "spec":{"targetRef":{"apiVersion":"apps/v1","kind":"Deployment","name":workload},
                "updatePolicy":{"updateMode":"Off"}}
    }
    actions.append(PatchAction(kind="PatchVPA", target=f"{namespace}/{workload}", patch=vpa_patch, preview="Enable VPA in Off mode for recommendations"))

    # Optional ASM Canary placeholder
    vs_patch = {
        "metadata": {"annotations":{"sre-copilot/plan":"canary 10% -> 30% -> 100%"}},
        "spec": {"http": [{"route":[{"destination":{"host": f"{workload}-v2"}, "weight":10},
                                       {"destination":{"host": f"{workload}"}, "weight":90}]}]}
    }
    actions.append(PatchAction(kind="VirtualServiceCanary", target=f"{namespace}/{workload}", patch=vs_patch, preview="If ASM present, stage canary via VirtualService"))

    return Plan(actions=actions, meta=meta)
