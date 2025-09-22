# Architecture — SRE-Copilot for GKE

![Architecture](./diagrams/SRE-Copilot-Architecture.png)

## Components
- **Online Boutique (namespace: `boutique`)** — unchanged baseline microservices app.
- **Agent System (namespace: `agent-system`)**
  - **Control Plane (Coordinator + Dashboard):** HTTP API + Web UI. Uses **Gemini** for: (a) risk summaries, (b) change‑plan drafts, (c) human‑readable rationales.
  - **Agents**
    - **API Change Guardian:** MCP adapters pull schemas; traffic samples; shadow calls; risk tags (**BREAKING_MAJOR**, **SOFT_WARNING**, **NON_BREAKING**).
    - **Performance & Capacity Optimizer:** Prometheus queries; P50/P95 vs requests/limits; HPA/VPA hints; PVC/Node TTF forecasts.
    - **Cluster Maintenance Concierge:** GKE API for node pools/versions; plans **maxSurge/maxUnavailable**; simulates PDB impact.
    - **Security Sentinel:** Trivy scan results; RBAC baseline drift; exposure (Ingress/LB) audit; WIF checks; emits Gatekeeper constraints.
- **Guarded Apply Path:** “Approve & Apply” triggers `kubectl-ai` wrapper (dry‑run by default), then apply with signed artifacts and recorded diffs.

## Data Flow (high level)
1. **Collect**: Agents query Prometheus/K8s/GKE APIs and MCP servers.
2. **Analyze**: Control Plane invokes **Gemini** to summarize risk & propose safe actions.
3. **Review**: UI shows diffs, blast‑radius previews, and rationales.
4. **Apply (gated)**: With approval → dry‑run → signed apply → record diffs/SBOM.

## Deployment
- GKE Autopilot cluster. Least‑privilege RBAC; no privileged pods.
- CI/CD: Build → Scan (Trivy) → Sign (cosign) → Helm package → OCI registry → `helm upgrade --install` umbrella chart.
