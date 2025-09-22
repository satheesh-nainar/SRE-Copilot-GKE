#!/usr/bin/env bash
set -euo pipefail

NS=${NS:-agent-system}
SVC=${SVC:-perf-capacity-optimizer}

echo "[*] Port-forwarding $SVC on 8080..."
kubectl -n "$NS" port-forward deploy/$SVC 8080:8080
