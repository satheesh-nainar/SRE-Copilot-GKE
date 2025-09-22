
#!/usr/bin/env bash
set -euo pipefail
NS="${1:-agent-system}"
SVC="$(kubectl get svc -n "$NS" -o name | grep api-change-guardian | head -n1 | cut -d/ -f2)"
kubectl -n "$NS" port-forward svc/"$SVC" 8080:80
