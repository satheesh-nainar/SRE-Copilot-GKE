# SRE‑Copilot for GKE

Agentic microservices that analyze an existing GKE app (**Online Boutique**) and continuously propose safe remediations in a web dashboard. They execute changes **only after explicit approval**, by calling Kubernetes/GKE control‑plane APIs. **No application code is modified.**

## Quickstart
1. **Install**: kubectl, helm, docker, make, go>=1.22, python>=3.11, gcloud.
2. `make init` — set up Python venvs, Go tools, and Helm dependencies.
3. (Optional) `make kind-e2e` — spin up a local kind cluster and install umbrella chart.
4. Or create GKE and deploy: `scripts/deploy_gke.sh <PROJECT_ID> <CLUSTER_NAME> <REGION_OR_ZONE>`.
5. `make build` — build local Docker images (kind) or via Cloud Build (see CI).
6. `make helm-dev` — install the umbrella chart into namespaces (`agent-system`, `boutique`).
7. `scripts/port_forward_ui.sh` — open control-plane UI at http://localhost:8080.
8. `make demo-seed` — load sample Findings/Runbooks/Approvals to try the Approve & Apply flow.
9. Review in UI, click **Approve & Apply** to execute (server‑side apply with dry‑run by default).
10. Explore dashboards via kube‑prometheus‑stack Grafana (see `grafana/` and `dashboards/`).

## Components
- **control‑plane** (FastAPI) – UI + Orchestrator + approvals, MCP tools, GitOps diff.
- **api‑change‑guardian** (Go) – schema drift detection, shadow calls, rollout planning.
- **perf‑capacity‑optimizer** (FastAPI) – right‑sizing, HPA/VPA recommendations, PVC/Node TTF.
- **security‑sentinel** (FastAPI) – Trivy image scans, RBAC drift, exposure checks, WIF gaps.
- **cluster‑maintenance‑concierge** (FastAPI) – GKE surge upgrades planning & disruption preview.
- **umbrella Helm chart** (`deploy/helm/sre-copilot`) – everything wired with ServiceMonitors, RBAC, NetworkPolicies, PodSecurity & resource policies.

## Security & Production defaults
- Non‑root containers, read‑only root FS, seccomp profile `RuntimeDefault`, capabilities dropped.
- Probes (liveness/readiness), resource requests/limits, PDBs, NetworkPolicies.
- SBOMs (Syft), image signing (cosign), vulnerability scanning (Trivy) in CI.
- GitHub Actions: build/scan/sign/push, release to OCI‑Helm, and deploy to GKE via WIF.
- Gatekeeper policy samples & phased rollout plan (in `services/security-sentinel/policies/`).

See `docs/` for runbooks, operations (maintenance windows), CI/CD details, and submission notes.
