
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime
from app.db.db import SessionLocal
from app.db.models import Approval
from app.schemas.api import ApprovalOut
from app.bus.nats_client import publish
from app.observability.metrics import APPROVALS

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.post("/approvals/{finding_id}", response_model=ApprovalOut)
async def approve(finding_id: str, db: Session = Depends(get_db)):
    a = Approval(finding_id=finding_id, approved=True, approved_at=datetime.utcnow())
    db.add(a); db.commit(); db.refresh(a)
    APPROVALS.labels("approve").inc()
    await publish(f"sre.approvals.{finding_id}", b"approved")
    return {
        "id": str(a.id),
        "finding_id": finding_id,
        "approved": True,
        "approver": None,
    }
