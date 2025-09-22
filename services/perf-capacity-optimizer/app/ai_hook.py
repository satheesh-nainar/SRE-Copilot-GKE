
from __future__ import annotations
from typing import Dict, Any
import httpx, os, asyncio

CONTROL_PLANE_URL = os.getenv("CONTROL_PLANE_URL", "http://localhost:8000")

async def annotate_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.post(f"{CONTROL_PLANE_URL}/api/llm/explain-plan", json={"payload": plan})
            r.raise_for_status()
            plan.setdefault("ai", {})["explanation"] = r.json().get("explanation", "")
    except Exception:
        pass
    return plan
