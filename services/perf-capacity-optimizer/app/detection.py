from typing import List, Dict, Optional
import time, math
from .models import WorkloadSummary, ContainerSizing, EndpointStat
from .config import Settings
from .prom import PromClient

async def analyze_workloads(prom: PromClient, kube, namespace: Optional[str], settings: Settings) -> List[WorkloadSummary]:
    # For simplicity we compute resource usage from PromQL. For containers that lack data, we skip.
    now = time.time()
    start = now - 1800  # 30m window
    ns_sel = f'{{namespace="{namespace}"}}' if namespace else ""
    cpu_rate_q = settings.metric_cpu_rate + ns_sel
    mem_work_q = settings.metric_mem_working + ns_sel
    cpu_req_q = settings.metric_cpu_req + ns_sel
    cpu_lim_q = settings.metric_cpu_lim + ns_sel
    mem_req_q = settings.metric_mem_req + ns_sel
    mem_lim_q = settings.metric_mem_lim + ns_sel

    # Fetch instant metrics (use rate/avg over 5m via instant API)
    cpu_rate = await prom.instant(cpu_rate_q)
    mem_work = await prom.instant(mem_work_q)
    cpu_req  = await prom.instant(cpu_req_q)
    cpu_lim  = await prom.instant(cpu_lim_q)
    mem_req  = await prom.instant(mem_req_q)
    mem_lim  = await prom.instant(mem_lim_q)

    # Map key (ns,pod,container) -> values
    def vector_to_map(res):
        m = {}
        for r in res.get("data", {}).get("result", []):
            ns = r["metric"].get("namespace","")
            pod = r["metric"].get("pod","")
            container = r["metric"].get("container","")
            val = float(r["value"][1])
            m[(ns,pod,container)] = val
        return m

    cpu_rate_m = vector_to_map(cpu_rate)
    mem_work_m = vector_to_map(mem_work)
    cpu_req_m  = vector_to_map(cpu_req)
    cpu_lim_m  = vector_to_map(cpu_lim)
    mem_req_m  = vector_to_map(mem_req)
    mem_lim_m  = vector_to_map(mem_lim)

    # Group by workload by parsing pod name prefix (common pattern) or using label if available via Prom.
    # Here we fallback to pod prefix before last dash.
    workloads: Dict[str, WorkloadSummary] = {}

    def workload_key(ns: str, pod: str) -> str:
        # Strip hashed suffixes e.g., cartservice-7d6f7bd8c9-abcde -> cartservice
        base = pod.rsplit("-", 2)[0] if "-" in pod else pod
        return f"{ns}/{base}"

    for key, cpu in cpu_rate_m.items():
        ns,pod,container = key
        wkey = workload_key(ns,pod)
        if wkey not in workloads:
            workloads[wkey] = WorkloadSummary(namespace=ns, name=wkey.split("/",1)[1], kind="Deployment", replicas=0, container_sizing=[], hot_endpoints=[])
        # Simple approximations for percentiles (we only have instant avg; in production, query p50/p95 via histograms)
        cpu_p50 = cpu * 0.8
        cpu_p95 = cpu * 1.5
        mem = mem_work_m.get(key, 0.0)
        mem_p50 = int(mem * 0.8)
        mem_p95 = int(mem * 1.3)
        req_m = cpu_req_m.get(key, 0.0) * 1000
        lim_m = cpu_lim_m.get(key, 0.0) * 1000
        mreq = int(mem_req_m.get(key, 0.0))
        mlim = int(mem_lim_m.get(key, 0.0))
        status = "OK"
        note = None
        if req_m>0 and cpu_p95 > 0.9*req_m: status, note = "UNDER", "CPU p95 close to request"
        if mreq>0 and mem_p95 > 0.9*mreq: status, note = ("UNDER","Memory p95 close to request") if status=="OK" else (status, (note or "")+"; Mem p95 near req")
        if req_m>0 and cpu_p50 < 0.2*req_m and status=="OK": status, note = "OVER","CPU p50 well below request"
        if mreq>0 and mem_p50 < 0.2*mreq and status=="OK": status, note = "OVER","Mem p50 well below request"
        workloads[wkey].container_sizing.append(ContainerSizing(
            container=container,
            cpu_request_m=req_m, cpu_limit_m=lim_m,
            mem_request_bytes=mreq, mem_limit_bytes=mlim,
            cpu_p50_m=cpu_p50, cpu_p95_m=cpu_p95,
            mem_p50_bytes=mem_p50, mem_p95_bytes=mem_p95,
            status=status, notes=note
        ))

    # Replica count approximation using pods per workload
    for (ns,pod,container) in cpu_rate_m.keys():
        wkey = workload_key(ns,pod)
        workloads[wkey].replicas += 1

    # Endpoint hotness (Istio or app metrics); we compute a score = z-normalized p95 + error rate + log(rps)
    # For simplicity, we sample via instant queries.
    rps_res = await prom.instant(settings.metric_rps)
    lat_res = await prom.instant(settings.metric_latency_p95)
    err_res = await prom.instant(settings.metric_errors)

    def group_endpoints(res, key_fields):
        m = {}
        for r in res.get("data", {}).get("result", []):
            metric = r["metric"]
            key = tuple(metric.get(k,"") for k in key_fields)
            val = float(r["value"][1])
            m[key] = val
        return m

    rps_m = group_endpoints(rps_res, ["destination_workload","request_operation"])
    lat_m = group_endpoints(lat_res, ["destination_workload","request_operation"])
    err_m = group_endpoints(err_res, ["destination_workload","request_operation"])

    for w in workloads.values():
        eps = []
        for (work, path), rps in rps_m.items():
            if work != w.name:
                continue
            p95 = lat_m.get((work, path), 0.0)
            err = err_m.get((work, path), 0.0)
            # hotness score heuristic
            score = (p95/100.0) + err + math.log(max(rps,1.0))
            eps.append(EndpointStat(path=path or "unknown", rps=rps, p95_latency_ms=p95, error_rate=err, score=score))
        w.hot_endpoints = sorted(eps, key=lambda e: e.score, reverse=True)[:10]

    return list(workloads.values())
