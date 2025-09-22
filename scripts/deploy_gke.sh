#!/usr/bin/env bash
# Usage: scripts/deploy_gke.sh <PROJECT_ID> <CLUSTER_NAME> <REGION_OR_ZONE> [ENV=dev] [RELEASE_NAME=sre-copilot] [NAMESPACE=agent-system]
set -euo pipefail

PROJECT_ID="${1:-}"
CLUSTER_NAME="${2:-}"
LOCATION="${3:-}"
ENV="${4:-dev}"
RELEASE="${5:-sre-copilot}"
NAMESPACE="${6:-agent-system}"

if [[ -z "$PROJECT_ID" || -z "$CLUSTER_NAME" || -z "$LOCATION" ]]; then
  echo "Usage: $0 <PROJECT_ID> <CLUSTER_NAME> <REGION_OR_ZONE> [ENV=dev] [RELEASE_NAME=sre-copilot] [NAMESPACE=agent-system]"
  exit 1
fi

echo "🔐 Authenticating gcloud"
gcloud config set project "$PROJECT_ID"
gcloud container clusters get-credentials "$CLUSTER_NAME" --location "$LOCATION"

VALUES="deploy/envs/${ENV}/values.yaml"
if [[ ! -f "$VALUES" ]]; then
  echo "Values file not found: $VALUES"
  exit 1
fi

echo "📦 Updating chart dependencies (best effort)"
helm dependency update deploy/helm/sre-copilot || true

echo "🚀 Deploying Helm release: $RELEASE to namespace: $NAMESPACE using $VALUES"
kubectl get ns "$NAMESPACE" >/dev/null 2>&1 || kubectl create ns "$NAMESPACE"
helm upgrade --install "$RELEASE" deploy/helm/sre-copilot -n "$NAMESPACE" -f "$VALUES" --history-max 10 --atomic
echo "✅ Deployment complete."
