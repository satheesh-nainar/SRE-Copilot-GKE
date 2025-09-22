#!/usr/bin/env bash
set -euo pipefail
PROJECT_ID="${1:-}"
REGION="${2:-us-central1}"
SERVICE="${3:-sre-copilot-demo}"

if [[ -z "${PROJECT_ID}" ]]; then
  echo "Usage: $0 <PROJECT_ID> [REGION] [SERVICE_NAME]" >&2
  exit 64
fi

gcloud config set project "$PROJECT_ID"

# Deploy straight from source using Cloud Build
pushd services/control-plane >/dev/null
gcloud run deploy "$SERVICE"   --source .   --region "$REGION"   --allow-unauthenticated   --set-env-vars DEMO_MODE=1   --memory=512Mi --cpu=1 --min-instances=0 --max-instances=3
popd >/dev/null

URL="$(gcloud run services describe "$SERVICE" --region "$REGION" --format='value(status.url)')"
echo "✅ Deployed: $URL"
