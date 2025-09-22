
# Cluster Maintenance Concierge

FastAPI microservice that plans **zero/near-zero downtime** GKE upgrades with **surge upgrades**, previews **disruptions vs PDBs**, and generates **approval‑gated** `gcloud` commands. Ships with Prometheus metrics, a small web UI, Helm chart, and a Grafana dashboard.

## Features
- GKE discovery (control plane / node pools, surge settings) via Workload Identity.
- K8s analysis (PDBs, Deployments) to flag risky workloads (e.g., replicas=1 + PDB).
- Heuristic **maxSurge/maxUnavailable** suggestions per node pool.
- **Maintenance windows** (docs/OPERATIONS.md) respected in planning.
- **Endpoints**: `/plan`, `/preview`, `/execute?dryRun=true`, and `/metrics`.
- **UI**: Gantt-like preview (estimates) and generated commands.
- **Metrics**: `planned_upgrades_total`, `risky_workloads_total`.

## Run locally
```bash
pip install -r requirements.txt
export PROJECT_ID="my-proj"
export LOCATION="asia-south1"
export CLUSTER_NAME="gke-autopilot-sre"
# Optional: mock nodepools
export GKE_FAKE_DATA_JSON="$(pwd)/fake_nodepools.json"

uvicorn app.main:app --reload --port 8080
# open http://localhost:8080/ui
```

`fake_nodepools.json` example:
```json
{
  "nodePools": [
    {"name":"web-pool","version":"1.29.6-gke.1124000","maxSurge":1,"maxUnavailable":0,"nodeCount":3},
    {"name":"backend-pool","version":"1.29.6-gke.1124000","maxSurge":1,"maxUnavailable":0,"nodeCount":4}
  ]
}
```

## In-cluster
- Service account uses **Workload Identity** for GKE API.
- RBAC: read-only access to Deployments, StatefulSets, PDBs.
- ServiceMonitor exposes `/metrics` for Managed Prometheus.

## Execute philosophy
By default, `/execute` **does not run** upgrades. It returns **gcloud commands** for the control-plane to present for approval and execute via a gated runner (e.g., a Kubernetes `Job` with `gcloud`).

## Configuration
Maintenance windows live in a ConfigMap mounted at `/config/ops.yaml`. See `docs/OPERATIONS.md` and `schemas/ops.schema.json`.

## Helm
The chart at `deploy/helm/cluster-maintenance-concierge` deploys the service with:
- Deployment, Service
- RBAC
- ServiceMonitor
- NetworkPolicy
- ConfigMap (ops.yaml)

## Tests
`pytest -q` runs a simple e2e that asserts a **BLOCKER** warning for a single‑replica + PDB workload.
