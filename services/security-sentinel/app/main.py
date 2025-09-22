import os, json, asyncio, time
from fastapi import FastAPI, Query, Body
from fastapi.responses import PlainTextResponse
from prometheus_client import Counter, Gauge, generate_latest, CollectorRegistry, CONTENT_TYPE_LATEST
from .models.schemas import ScanAllRequest, ScanAllResponse, ExposureAuditResponse, RBACBaselineResponse, GatekeeperPlanResponse
from .clients.k8s import K8sClient
from .scanners.images import ImageScanner
from .scanners.exposure import ExposureScanner
from .scanners.rbac import RBACScanner
from .scanners.wif import WIFChecker
from .scanners.gatekeeper import GatekeeperPlanner

app = FastAPI(title="Security Sentinel", version="1.0.0")

# Prometheus
registry = CollectorRegistry()
image_criticals_total = Gauge("image_criticals_total", "Total critical vulnerabilities found in images", ["namespace", "image"], registry=registry)
exposure_violations_total = Gauge("exposure_violations_total", "Total exposure violations", ["namespace", "resource_kind"], registry=registry)
rbac_drift_total = Gauge("rbac_drift_total", "Total RBAC drift items", ["namespace", "kind"], registry=registry)

@app.get("/healthz")
def healthz():
    return {"status": "ok"}

@app.get("/metrics", response_class=PlainTextResponse)
def metrics():
    return PlainTextResponse(generate_latest(registry), media_type=CONTENT_TYPE_LATEST)

@app.post("/scan/all", response_model=ScanAllResponse)
async def scan_all(req: ScanAllRequest):
    k = K8sClient()
    images = k.list_unique_images(namespaces=req.namespaces or [])
    img_scanner = ImageScanner()
    results = []
    crit_total = 0
    for info in images:
        img = info["image"]
        ns = info["namespace"]
        scan = await img_scanner.scan_image(img)
        severity = img_scanner.summarize(scan)
        crit = severity.get("CRITICAL", 0)
        crit_total += crit
        image_criticals_total.labels(namespace=ns, image=img).set(crit)
        results.append({"namespace": ns, "image": img, "summary": severity, "raw": scan})
    # WIF quick check
    wif = WIFChecker(k).audit()
    return ScanAllResponse(results=results, criticals=crit_total, wif=wif)

@app.get("/exposure/audit", response_model=ExposureAuditResponse)
async def exposure_audit(namespaces: list[str] | None = Query(default=None)):
    k = K8sClient()
    ex = ExposureScanner(k)
    report = ex.audit(namespaces or [])
    # metrics
    for v in report["violations"]:
        exposure_violations_total.labels(namespace=v.get("namespace", "cluster"), resource_kind=v["kind"]).inc(1)
    return ExposureAuditResponse(**report)

@app.get("/rbac/baseline", response_model=RBACBaselineResponse)
def rbac_get():
    k = K8sClient()
    r = RBACScanner(k)
    return RBACScanner(k).get_or_diff_baseline()

@app.post("/rbac/baseline", response_model=RBACBaselineResponse)
def rbac_post():
    k = K8sClient()
    r = RBACScanner(k)
    return r.capture_or_update_baseline()

@app.get("/gatekeeper/plan", response_model=GatekeeperPlanResponse)
def gatekeeper_plan():
    k = K8sClient()
    g = GatekeeperPlanner(k)
    return g.generate_plan()
