
import os
import json
import math
import logging
from typing import Optional, Dict, Any, List
from fastapi import FastAPI, Query, HTTPException, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from prometheus_client import Counter, generate_latest, CollectorRegistry, CONTENT_TYPE_LATEST
from .config import load_ops_config
from .gke_client import GKEClient, NodePoolInfo, ClusterInfo
from .k8s_analyzer import KubeAnalyzer, WorkloadRisk
from .planner import UpgradePlanner, PlanOptions, PlanResult
from .executor import generate_upgrade_commands

log = logging.getLogger("cluster-maintenance-concierge")
logging.basicConfig(level=os.getenv("LOG_LEVEL","INFO"))

app = FastAPI(title="Cluster Maintenance Concierge", version="1.0.0")

# Serve static UI
static_dir = os.path.join(os.path.dirname(__file__), "static")
app.mount("/ui", StaticFiles(directory=static_dir, html=True), name="ui")

# Prometheus metrics
registry = CollectorRegistry()
planned_upgrades_total = Counter("planned_upgrades_total", "Number of upgrade plans generated", registry=registry)
risky_workloads_total = Counter("risky_workloads_total", "Number of risky workloads detected during preview", registry=registry)

# Models for API
class PlanRequest(BaseModel):
    desiredControlPlaneVersion: Optional[str] = Field(None, description="Target control plane version (e.g., 1.30.4-gke.0)")
    desiredNodeVersion: Optional[str] = Field(None, description="Target node version (e.g., 1.30.4-gke.0)")
    perPoolOverrides: Dict[str, Dict[str, Any]] = Field(default_factory=dict, description="Overrides by node pool name (maxSurge,maxUnavailable,targetVersion)")
    timePerNodeMinutes: int = Field(default=8, ge=4, le=60, description="Estimated minutes to upgrade a single node")
    respectMaintenanceWindows: bool = Field(default=True)

class ExecuteRequest(BaseModel):
    dryRun: bool = True
    apply: bool = False  # gate actual execution (normally false; approvals handled in control-plane)
    plan: Optional[PlanRequest] = None

def _mk_clients() -> tuple[GKEClient, KubeAnalyzer, dict]:
    cfg = load_ops_config(os.getenv("OPS_CONFIG_PATH", "/config/ops.yaml"))
    gke = GKEClient(
        project=os.getenv("PROJECT_ID",""),
        location=os.getenv("LOCATION",""),
        cluster=os.getenv("CLUSTER_NAME",""),
        use_mock=bool(os.getenv("GKE_FAKE_DATA_JSON")),
        fake_json_path=os.getenv("GKE_FAKE_DATA_JSON","")
    )
    ka = KubeAnalyzer()
    return gke, ka, cfg

@app.get("/", response_class=HTMLResponse)
def root():
    return f'<meta http-equiv="refresh" content="0; url=/ui" />'

@app.get("/metrics")
def metrics():
    data = generate_latest(registry)
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)

@app.post("/preview")
def preview(plan: PlanRequest) -> Dict[str, Any]:
    gke, ka, ops_cfg = _mk_clients()
    cluster: ClusterInfo = gke.get_cluster_info()
    nodepools: List[NodePoolInfo] = gke.list_node_pools()
    planner = UpgradePlanner(ops_cfg)
    options = PlanOptions(
        desired_cp=plan.desiredControlPlaneVersion,
        desired_node=plan.desiredNodeVersion,
        per_pool_overrides=plan.perPoolOverrides,
        time_per_node_min=plan.timePerNodeMinutes,
        respect_windows=plan.respectMaintenanceWindows
    )
    # Analyze workloads/PDBs to estimate risk and concurrency
    risks: List[WorkloadRisk] = ka.preview_risk(nodepools=nodepools)
    risky_workloads_total.inc(len([r for r in risks if r.level in ("HIGH","BLOCKER")]))
    # Build plan
    plan_result: PlanResult = planner.build_plan(cluster, nodepools, risks, options)
    return JSONResponse(content={
        "cluster": cluster.model_dump(),
        "nodePools": [np.model_dump() for np in nodepools],
        "risks": [r.model_dump() for r in risks],
        "plan": plan_result.model_dump(),
    })

@app.post("/plan")
def plan(plan: PlanRequest) -> Dict[str, Any]:
    # Alias to preview for now, increments counter
    out = preview(plan)
    planned_upgrades_total.inc()
    return out

@app.post("/execute")
def execute(exe: ExecuteRequest) -> Dict[str, Any]:
    gke, ka, ops_cfg = _mk_clients()
    cluster: ClusterInfo = gke.get_cluster_info()
    nodepools: List[NodePoolInfo] = gke.list_node_pools()
    planner = UpgradePlanner(ops_cfg)
    options = PlanOptions(
        desired_cp=exe.plan.desiredControlPlaneVersion if exe.plan else None,
        desired_node=exe.plan.desiredNodeVersion if exe.plan else None,
        per_pool_overrides=exe.plan.perPoolOverrides if exe.plan else {},
        time_per_node_min=exe.plan.timePerNodeMinutes if exe.plan else 8,
        respect_windows=exe.plan.respectMaintenanceWindows if exe.plan else True
    )
    risks: List[WorkloadRisk] = ka.preview_risk(nodepools=nodepools)
    plan_result: PlanResult = planner.build_plan(cluster, nodepools, risks, options)
    cmds = generate_upgrade_commands(cluster, plan_result)
    # For safety, default to dry-run; execution is gated by control-plane approval in real flows.
    executed = False
    if exe.apply and not exe.dryRun:
        # In production, this might create a Kubernetes Job to run gcloud with Workload Identity
        # Here we only return the commands and mark not executed.
        executed = False
    return JSONResponse(content={
        "cluster": cluster.model_dump(),
        "plan": plan_result.model_dump(),
        "commands": cmds,
        "executed": executed,
        "note": "Execution is approval-gated; returning generated gcloud commands only."
    })
