
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Any, Dict
from . import gemini

router = APIRouter(prefix="/llm", tags=["llm"])

class JsonBody(BaseModel):
    payload: Dict[str, Any] = Field(..., description="Arbitrary JSON")

@router.post("/summarize-finding")
async def summarize_finding(body: JsonBody):
    try:
        return await gemini.summarize_finding(body.payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/explain-plan")
async def explain_plan(body: JsonBody):
    try:
        return await gemini.explain_plan(body.payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/risk-label")
async def risk_label(body: JsonBody):
    try:
        return await gemini.risk_label(body.payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/healthz")
async def healthz():
    return {"ok": True}
