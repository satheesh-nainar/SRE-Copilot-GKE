from pydantic import BaseModel, Field
from typing import Any, List, Dict, Optional

class ScanResult(BaseModel):
    namespace: str
    image: str
    summary: Dict[str, int]
    raw: Dict[str, Any] | None = None

class WIFFinding(BaseModel):
    namespace: str
    service_account: str
    issue: str
    recommendation: str

class ScanAllRequest(BaseModel):
    namespaces: Optional[List[str]] = None

class ScanAllResponse(BaseModel):
    results: List[ScanResult]
    criticals: int = 0
    wif: List[WIFFinding] = []

class ExposureViolation(BaseModel):
    kind: str
    name: str
    namespace: str | None = None
    reason: str
    suggestion: str

class ExposureAuditResponse(BaseModel):
    violations: List[ExposureViolation]
    summary: Dict[str, int]

class RBACDriftItem(BaseModel):
    kind: str
    namespace: str | None = None
    name: str
    diff: Dict[str, Any]

class RBACBaselineResponse(BaseModel):
    baseline_captured: bool
    drift: List[RBACDriftItem]
    summary: Dict[str, int]

class GatekeeperPhase(BaseModel):
    name: str
    description: str
    constraints: List[Dict[str, Any]]

class GatekeeperPlanResponse(BaseModel):
    templates: List[Dict[str, Any]]
    phases: List[GatekeeperPhase]
