
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
import json, asyncio
from app.db.db import SessionLocal
from app.db.models import Finding
from app.schemas.api import FindingIn, FindingOut
from app.observability.metrics import FINDINGS_CREATED
from app.bus.nats_client import publish

router = APIRouter()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

@router.get("/findings")
def list_findings(db: Session = Depends(get_db)):
    items = db.query(Finding).order_by(Finding.created_at.desc()).all()
    return [
        {
            "id": str(f.id),
            "kind": f.kind,
            "title": f.title,
            "details": f.details,
            "status": f.status,
            "ai_summary": f.ai_summary,
            "ai_risk_label": f.ai_risk_label,
            "ai_recommendations": f.ai_recommendations,
        } for f in items
    ]

@router.post("/findings", response_model=FindingOut)
async def create_finding(payload: FindingIn, db: Session = Depends(get_db)):
    f = Finding(kind=payload.kind, title=payload.title, details=payload.details)
    db.add(f); db.commit(); db.refresh(f)
    FINDINGS_CREATED.labels(payload.kind).inc()
    # publish creation event for annotator
    subject = f"sre.findings.created.{f.id}"
    asyncio.create_task(publish(subject, json.dumps({
        "id": str(f.id), "kind": f.kind, "title": f.title, "details": f.details
    }).encode("utf-8")))
    return {"id": str(f.id), "status": f.status, **payload.model_dump()}
