
from __future__ import annotations
import os, json, asyncio
from typing import Any, Dict
from dataclasses import dataclass
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import httpx

_BACKEND = os.getenv("GEMINI_BACKEND", "GOOGLE").upper()  # GOOGLE | VERTEX
_MODEL = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
_MAX_TOKENS = int(os.getenv("GEMINI_MAX_TOKENS", "1024"))
_TEMPERATURE = float(os.getenv("GEMINI_TEMPERATURE", "0.2"))

if _BACKEND == "GOOGLE":
    import google.generativeai as genai
    api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_BACKEND=GOOGLE requires GOOGLE_API_KEY")
    genai.configure(api_key=api_key)
    _google_model = genai.GenerativeModel(_MODEL)

if _BACKEND == "VERTEX":
    from vertexai import init as vertex_init
    from vertexai.generative_models import GenerativeModel
    project = os.getenv("VERTEX_PROJECT")
    location = os.getenv("VERTEX_LOCATION", "us-central1")
    if not project:
        raise RuntimeError("GEMINI_BACKEND=VERTEX requires VERTEX_PROJECT")
    vertex_init(project=project, location=location)
    _vertex_model = GenerativeModel(_MODEL)

class TransientLlmError(Exception): ...
class FatalLlmError(Exception): ...

@dataclass
class LlmResult:
    text: str

def _prompt(header: str, payload: Dict[str, Any]) -> str:
    return (
        f"{header}\n"
        "Return concise, operational output. Prefer bullet points. If recommending Kubernetes changes, "
        "propose server-side apply patches or MCP tool calls. Input (JSON):\n"
        f"{json.dumps(payload, indent=2)}"
    )

@retry(reraise=True, stop=stop_after_attempt(3), wait=wait_exponential(min=1, max=8), retry=retry_if_exception_type(TransientLlmError))
async def _generate(prompt: str) -> LlmResult:
    try:
        if _BACKEND == "GOOGLE":
            def _sync():
                return _google_model.generate_content(prompt, generation_config={
                    "temperature": _TEMPERATURE, "max_output_tokens": _MAX_TOKENS
                })
            resp = await asyncio.to_thread(_sync)
            return LlmResult(text=(getattr(resp, "text", "") or "").strip())
        elif _BACKEND == "VERTEX":
            def _sync_v():
                return _vertex_model.generate_content(prompt, generation_config={
                    "temperature": _TEMPERATURE, "max_output_tokens": _MAX_TOKENS
                })
            resp = await asyncio.to_thread(_sync_v)
            return LlmResult(text=(resp.text or "").strip())
        else:
            raise FatalLlmError("Unknown GEMINI_BACKEND")
    except Exception as e:
        msg = str(e).lower()
        if "unavailable" in msg or "quota" in msg or "timeout" in msg:
            raise TransientLlmError(str(e))
        raise

def _extract_risk(text: str) -> str:
    t = text.upper()
    for label in ("CRITICAL","HIGH","MEDIUM","LOW"):
        if label in t: return "CRITICAL" if label=="CRITICAL" else label
    return "UNKNOWN"

async def summarize_finding(finding: Dict[str, Any]) -> Dict[str, Any]:
    res = await _generate(_prompt(
        "Summarize this SRE finding and propose safe remediation steps. Include a short risk label (LOW/MEDIUM/HIGH) and 2-5 recommended actions.",
        finding
    ))
    return {
        "summary": res.text,
        "risk_label": _extract_risk(res.text),
        "recommendations": res.text,
    }

async def explain_plan(plan: Dict[str, Any]) -> Dict[str, Any]:
    res = await _generate(_prompt(
        "Explain this plan for a Kubernetes/GKE operator. Highlight blast radius, rollback, and guardrails.",
        plan
    ))
    return {"explanation": res.text}

async def risk_label(finding: Dict[str, Any]) -> Dict[str, Any]:
    res = await _generate(_prompt(
        "Classify overall risk as LOW/MEDIUM/HIGH and give one-line justification.",
        finding
    ))
    return {"risk_label": _extract_risk(res.text), "rationale": res.text}
