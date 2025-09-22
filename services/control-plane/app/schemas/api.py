
from pydantic import BaseModel
from typing import Any, Dict, Optional

class FindingIn(BaseModel):
    kind: str
    title: str
    details: Dict[str, Any]

class FindingOut(FindingIn):
    id: str
    status: str
    ai_summary: Optional[str] = None
    ai_risk_label: Optional[str] = None
    ai_recommendations: Optional[str] = None

class ApprovalOut(BaseModel):
    id: str
    finding_id: str
    approved: bool
    approver: Optional[str] = None
