
# API Change Guardian — SRE‑Copilot for GKE

**Purpose**: Detect API schema drift and backward‑compatibility risks for Online Boutique services, safely shadow/dry‑run candidate endpoints, and generate versioned rollout plans (e.g. `/v2`) with staged canary via ASM VirtualService (optional).

## Features
- **Schema Drift Detection**: Compare live traffic payloads vs source‑of‑truth (OpenAPI/JSON Schema via MCP) for field drops, type changes, required fields.
- **Risk Tagging**: `BREAKING_MAJOR`, `SOFT_WARNING`, `NON_BREAKING`.
- **Shadow/Dry‑Run**: Replay live requests to candidate endpoints (with `X-Shadow: true`), compute status/latency deltas and response body hashes.
- **Findings Store**: Persist findings with evidence in Postgres (via control‑plane DB).
- **Plan Generation**: Produce `/v2` rollout runbook and an optional **ASM VirtualService** with 1→5→20→50→100% canary and automatic halt on SLO breach.
- **Metrics**: Prometheus counters/gauges + Grafana dashboard.
- **UI**: Minimal web UI for schema & response diffs and a **Generate v2 Plan** action.
- **Tests**: Go unit test for drift detection + KinD e2e harness stub.

## Quick start (local)
```bash
# 1) Build and run
cd services/api-change-guardian
make run

# Env vars:
#  - PORT=8080
#  - DB_DSN=postgres://user:pass@localhost:5432/copilot?sslmode=disable
#  - MCP_ENDPOINTS=http://frontend:8080/openapi.json,http://checkoutservice:8080/openapi.json
#  - TRAFFIC_TAP=envoy # or file:/var/log/envoy/access.jsonl

# 2) Open UI
open http://localhost:8080/
```

## Kubernetes deploy (Helm)
```bash
cd services/api-change-guardian/helm/api-change-guardian
helm upgrade --install api-change-guardian . -n agent-system --create-namespace   --set image.repository=ghcr.io/yourorg/api-change-guardian   --set image.tag=v0.1.0   --set env.DB_DSN="postgres://user:pass@control-plane-postgres:5432/copilot?sslmode=disable"
```

## Endpoints
- `POST /watch/start` — start schema & traffic watchers.
- `GET  /findings` — list findings (query: `service`, `risk`).
- `POST /plan/{service}` — generate v2 plan & ASM VirtualService manifest.
- `POST /shadow/test` — ad‑hoc shadow run for an endpoint with sample payload.

## Notes
- For gRPC‑only services, publish OpenAPI via grpc‑gateway or protoc plugins, or attach JSON Schemas via MCP.
- PII masking is pluggable (`internal/shadow/mask.go`) — extend as needed.
