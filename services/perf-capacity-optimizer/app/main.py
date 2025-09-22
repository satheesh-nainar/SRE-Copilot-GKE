#!/usr/bin/env python3
import os
import math
import json
import time
from typing import List, Optional, Dict, Any
from fastapi import FastAPI, Query, HTTPException, Header, Body
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn

from .config import Settings, load_settings
from .prom import PromClient
from .k8s import KubeClient
from .detection import analyze_workloads, WorkloadSummary
from .hpa_vpa import recommend_for_workload, Plan, PatchAction
from .forecast import forecast_pvc_ttf, NodeFsForecast
from .utils import now_utc_iso
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.requests import Request
from starlette.responses import Response

app = FastAPI(title="Perf & Capacity Optimizer", version="1.0.0")

settings: Settings = load_settings()
prom = PromClient(base_url=settings.prometheus_url, default_step=settings.prometheus_step)
kube = KubeClient(in_cluster=settings.in_cluster)

# Prometheus exporter metrics for this service
MET_RIGHTSIZE = Counter("rightsize_recommendations_total", "Total right-size recs generated")
MET_PVC_TTF = Gauge("pvc_ttf_hours", "PVC time-to-full (hours)", ["namespace", "pvc"])
MET_HPA_RECS = Counter("hpa_recommendations_total", "Total HPA recommendations made")
MET_ENDPOINTS = Gauge("endpoint_hotness_score", "Hotness score per endpoint", ["namespace", "workload", "path"])
REQ_LATENCY = Histogram("optimizer_request_latency_seconds", "Latency of optimizer API calls", buckets=(.05,.1,.25,.5,1,2,5,10))

class AnalyzeResponse(BaseModel):
    timestamp: str
    namespace: Optional[str] = None
    workloads: List[WorkloadSummary]

class RecommendResponse(BaseModel):
    timestamp: str
    namespace: str
    workload: str
    plan: Plan

class PVCForecastItem(BaseModel):
    namespace: str
    pvc: str
    capacity_bytes: int
    used_bytes: int
    ttf_hours: Optional[float] = None
    bucket: str

class PVCForecastResponse(BaseModel):
    timestamp: str
    items: List[PVCForecastItem]

@app.get("/healthz")
def healthz():
    return {"ok": True, "ts": now_utc_iso()}

@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

def _validate_namespace(ns: Optional[str]) -> Optional[str]:
    if not ns:
        return ns
    allowed = settings.namespaces
    if allowed and ns not in allowed:
        raise HTTPException(status_code=403, detail=f"Namespace '{ns}' not in allowed list {allowed}")
    return ns

@app.get("/analyze", response_model=AnalyzeResponse)
@REQ_LATENCY.time()
async def analyze(namespace: Optional[str] = Query(None, description="K8s namespace filter")):
    ns = _validate_namespace(namespace)
    workloads = await analyze_workloads(prom, kube, ns, settings)
    # Export endpoints' hotness
    for w in workloads:
        if w.hot_endpoints:
            for ep in w.hot_endpoints[:10]:
                MET_ENDPOINTS.labels(w.namespace, w.name, ep.path).set(ep.score)
    return AnalyzeResponse(timestamp=now_utc_iso(), namespace=ns, workloads=workloads)

@app.get("/recommend/{workload}", response_model=RecommendResponse)
@REQ_LATENCY.time()
async def recommend(workload: str, namespace: str = Query(...)):
    ns = _validate_namespace(namespace)
    plan = await recommend_for_workload(prom, kube, ns, workload, settings)
    MET_RIGHTSIZE.inc(len([a for a in plan.actions if a.kind in ('PatchRequestsLimits','PatchVPA')]))
    MET_HPA_RECS.inc(len([a for a in plan.actions if a.kind == 'ApplyHPA']))
    return RecommendResponse(timestamp=now_utc_iso(), namespace=ns, workload=workload, plan=plan)

class ApplyRequest(BaseModel):
    plan: Plan

@app.post("/plan/apply")
@REQ_LATENCY.time()
async def apply_plan(req: ApplyRequest, dryRun: bool = Query(True), x_approval_token: Optional[str] = Header(None)):
    if not dryRun:
        if settings.approval_token and x_approval_token != settings.approval_token:
            raise HTTPException(status_code=403, detail="Approval token missing or invalid")
    results = []
    for action in req.plan.actions:
        if dryRun:
            results.append({"action": action.kind, "target": action.target, "dryRun": True})
            continue
        try:
            await kube.apply_action(action)
            results.append({"action": action.kind, "target": action.target, "ok": True})
        except Exception as e:
            results.append({"action": action.kind, "target": action.target, "ok": False, "error": str(e)})
    return JSONResponse({"timestamp": now_utc_iso(), "dryRun": dryRun, "results": results})

@app.get("/pvc/forecast", response_model=PVCForecastResponse)
@REQ_LATENCY.time()
async def pvc_forecast(namespace: Optional[str] = Query(None)):
    ns = _validate_namespace(namespace)
    forecasts = await forecast_pvc_ttf(prom, ns, settings)
    items = []
    for f in forecasts:
        if f.ttf_hours is not None:
            MET_PVC_TTF.labels(f.namespace, f.pvc).set(f.ttf_hours)
        items.append(PVCForecastItem(**f.dict()))
    return PVCForecastResponse(timestamp=now_utc_iso(), items=items)

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=int(os.getenv("PORT", "8080")), reload=False)
