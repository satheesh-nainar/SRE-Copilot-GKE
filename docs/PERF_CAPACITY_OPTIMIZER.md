# Performance & Capacity Optimizer

Namespace: `agent-system` (service) analyzing base app namespace: `boutique`.

## What this does
- Detects hot endpoints, saturation and mis-sized pods (requests/limits).
- Suggests HPA/VPA updates (min/max replicas, target metrics) with guardrails.
- Forecasts PVC and node filesystem usage; alerts with time‑to‑full (TTF) and remediation suggestions.
- Optionally stages canary rollouts via ASM (VirtualService patch) for risky changes.

## API
- `GET /healthz`
- `GET /metrics` – Prometheus exporter (counters: `rightsize_recommendations_total`, `hpa_recommendations_total`, gauges: `pvc_ttf_hours`, `endpoint_hotness_score`).
- `GET /analyze?namespace=boutique`
- `GET /recommend/{workload}?namespace=boutique`
- `GET /pvc/forecast?namespace=boutique`
- `POST /plan/apply?dryRun=true` (header `X-Approval-Token` when `dryRun=false`)

## Deploy (Helm)
```bash
helm upgrade -i perf-capacity-optimizer ./deploy/helm/perf-capacity-optimizer       -n agent-system --create-namespace       --set env.PROMETHEUS_URL=http://kube-prometheus-stack-prometheus.monitoring:9090       --set env.NAMESPACES="boutique"       --set env.MIN_REPLICAS=2 --set env.TARGET_CPU_UTILIZATION=70
```

## RBAC
- Read cluster role: list/get pods, nodes, PVC, deployments/statefulsets, HPA/VPA.
- Apply role: patch deployments/statefulsets, create/patch HPA/VPA, patch PVC, create jobs, patch VirtualService.

## Grafana
Import JSON dashboards from `grafana/dashboards/`:
- `workload_sizing.json`
- `endpoint_hot_paths.json`
- `pvc_ttf.json`

## e2e (demo)
- Mis-size a `Deployment` in `boutique`, create a small PVC, run a filler Job that writes data. 
- Call `/analyze` and `/pvc/forecast`; verify TTF buckets (red/amber/yellow) and right-size suggestions.
