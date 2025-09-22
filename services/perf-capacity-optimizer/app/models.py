from typing import List, Optional, Dict
from pydantic import BaseModel

class EndpointStat(BaseModel):
    path: str
    rps: float = 0.0
    p95_latency_ms: float = 0.0
    error_rate: float = 0.0
    score: float = 0.0  # combined hotness score

class ContainerSizing(BaseModel):
    container: str
    cpu_request_m: float
    cpu_limit_m: float
    mem_request_bytes: int
    mem_limit_bytes: int
    cpu_p50_m: float
    cpu_p95_m: float
    mem_p50_bytes: int
    mem_p95_bytes: int
    status: str  # UNDER, OVER, OK
    notes: Optional[str] = None

class WorkloadSummary(BaseModel):
    namespace: str
    name: str
    kind: str  # Deployment/StatefulSet
    replicas: int
    container_sizing: List[ContainerSizing]
    hot_endpoints: List[EndpointStat] = []

class PlanMeta(BaseModel):
    risk: str  # LOW/MEDIUM/HIGH
    rationale: str

class PatchAction(BaseModel):
    kind: str  # PatchRequestsLimits / ApplyHPA / PatchVPA / VirtualServiceCanary / PVCResizePlan / NewPVCWithCopyJob
    target: str  # namespaced name or resource id
    patch: Dict  # kubernetes patch or object spec
    preview: Optional[str] = None

class Plan(BaseModel):
    actions: List[PatchAction]
    meta: PlanMeta

class PVCForecast(BaseModel):
    namespace: str
    pvc: str
    capacity_bytes: int
    used_bytes: int
    ttf_hours: Optional[float] = None
    bucket: str  # red/amber/yellow/green
