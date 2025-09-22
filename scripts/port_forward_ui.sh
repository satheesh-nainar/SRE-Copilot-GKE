
#!/usr/bin/env bash
set -euo pipefail
NS=${1:-agent-system}
kubectl -n "$NS" port-forward svc/sre-copilot-control-plane 8080:8080
