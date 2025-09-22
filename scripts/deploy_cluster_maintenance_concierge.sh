
#!/usr/bin/env bash
set -euo pipefail

NS="${1:-agent-system}"
RELEASE="${2:-cmc}"
PROJECT_ID="${PROJECT_ID:-}"
LOCATION="${LOCATION:-}"
CLUSTER_NAME="${CLUSTER_NAME:-}"

if [[ -z "$PROJECT_ID" || -z "$LOCATION" || -z "$CLUSTER_NAME" ]]; then
  echo "Set PROJECT_ID, LOCATION, CLUSTER_NAME envs."
  exit 1
fi

helm upgrade --install "$RELEASE" ./deploy/helm/cluster-maintenance-concierge \
  --namespace "$NS" --create-namespace \
  --set env.PROJECT_ID="$PROJECT_ID" \
  --set env.LOCATION="$LOCATION" \
  --set env.CLUSTER_NAME="$CLUSTER_NAME"
