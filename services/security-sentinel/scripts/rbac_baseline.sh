#!/usr/bin/env bash
set -euo pipefail
BASELINE_PATH="${RBAC_BASELINE_PATH:-/data/rbac-baseline.json}"
echo "[INFO] Capturing RBAC baseline to $BASELINE_PATH"
curl -s -X POST http://localhost:${PORT:-8080}/rbac/baseline | jq .
