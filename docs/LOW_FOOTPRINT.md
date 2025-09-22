# Low-Footprint Profile for SRE‑Copilot (GKE Autopilot friendly)

This profile minimizes CPU, memory, external IPs, and persistent disks so the demo can run on tiny quotas and on trial projects.

## What changes
- **Requests/Limits wired** into every service's Deployment. Defaults set to very small values (≈30m CPU / 64–128Mi).
- **Postgres disabled**; Control‑Plane uses **SQLite (`/tmp/copilot.db`)** to avoid Persistent Disk usage.
- **kube-prometheus-stack disabled** to avoid extra pods and 10Gi Prometheus PV.
- **Service types = `ClusterIP`** so no new external IPv4 addresses are consumed.
- **ServiceMonitors disabled** (you can re‑enable later if you have capacity).

## Install / upgrade
```bash
# From repo root
helm upgrade --install sre-copilot deploy/helm/sre-copilot \
  --namespace agent-system --create-namespace \
  -f deploy/envs/dev/values.yaml \
  -f deploy/envs/dev/autopilot.yaml \
  -f deploy/envs/dev/values-low-footprint.yaml
```

If you previously installed with Prometheus or Postgres enabled, remove those resources first:
```bash
helm uninstall sre-copilot -n agent-system || true
kubectl delete pvc -n agent-system --all || true
```

## Tuning
- If pods still hit limits, bump *only* `limits.memory` to `192Mi` (or `256Mi`) for the service that OOM‑killed.
- To keep minimal disks, prefer SQLite for the control-plane in demos. Switch back to Postgres later by setting:
  ```yaml
  postgres.enabled: true
  control-plane:
    config:
      databaseUrl: postgresql://copilot:copilot@sre-copilot-postgres-postgresql:5432/copilot
  ```
- To re‑enable Grafana/Prometheus when quotas allow:
  ```yaml
  kubePrometheusStack.enabled: true
  ```
