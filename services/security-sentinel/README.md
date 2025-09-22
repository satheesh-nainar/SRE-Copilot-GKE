# Security Sentinel (SRE‑Copilot‑GKE)

Security Sentinel continuously audits your GKE cluster for image vulnerabilities, risky exposures,
RBAC drift, and Workload Identity Federation (WIF) gaps. It can also generate OPA Gatekeeper policies
and a phased rollout plan (audit → dry‑run → enforce).

## Features
- **Image Vulnerabilities (Trivy)**: Scans images from running Pods or from registries configured in `policy/allowed_registries.yaml`.
- **Exposure Audit**: Flags public Services/Ingress/Gateway except those explicitly allowed.
- **RBAC Drift**: Diffs live Roles/ClusterRoles/Bindings against a captured baseline.
- **WIF Checks**: Verifies SA annotations and recommends minimum IAM roles.
- **Gatekeeper Plan**: Emits ConstraintTemplates + Constraints with a phased rollout.
- **Prometheus Metrics**: `image_criticals_total`, `exposure_violations_total`, `rbac_drift_total`.
- **HTTP API**: `/scan/all`, `/exposure/audit`, `/rbac/baseline`, `/gatekeeper/plan`, `/metrics`.

## Quick start (locally)
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export KUBECONFIG=~/.kube/config  # or run in-cluster
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

## In cluster
Deploy with Helm:
```bash
helm upgrade --install security-sentinel ./deploy/helm/security-sentinel -n agent-system --create-namespace
```

## Trivy Options
- If Trivy CLI is available in the container, the scanner will use `trivy image --format json <image>`.
- If `TRIVY_SERVER_URL` is set, the scanner will use Trivy server mode (recommended for performance).

## Policies
- `policies/allowed_exposures.yaml`: list of services/ingresses permitted to be public.
- `policies/rbac_minimum.yaml`: minimal verbs/resources per namespace.
- `policies/allowed_registries.yaml`: which registries are allowed for images.

## RBAC Baseline
POST `/rbac/baseline` to capture or update baseline (stored in a ConfigMap or mounted PV at `/data/rbac-baseline.json`).
GET `/rbac/baseline` returns baseline and the computed drift.

## Gatekeeper
GET `/gatekeeper/plan` emits a full plan with ConstraintTemplates/Constraints and rollout phases:
- Phase 0: `enforcementAction: dryrun`
- Phase 1: `enforcementAction: warn` (optional)
- Phase 2: `enforcementAction: deny`

## Metrics
Exposed on `/metrics` via Prometheus client and ServiceMonitor in Helm chart.

## e2e Tests (suggested)
- Expose an internal service with a public `Ingress` and verify `/exposure/audit` reports it.
- Create an over-permissive Role (`*` verbs) and verify `/rbac/baseline` drift.
- Run `/gatekeeper/plan` and apply the `audit` phase to see violations without blocking.

See `tests/` for examples.
