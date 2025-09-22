#!/usr/bin/env bash
set -euo pipefail

### === CONFIG ===
PROJECT_ID="${PROJECT_ID:-adept-vine-472308-s8}"

OLD_REGION="${OLD_REGION:-asia-south1}"
NEW_REGION="${NEW_REGION:-us-central1}"

CLUSTER_NAME="${CLUSTER_NAME:-gke-autopilot-sre}"
AR_REPO="${AR_REPO:-sre-copilot}"          # docker repo name (no region here)

# If you created any *custom* Google Service Accounts for workloads, list them here (short names only).
# Example: ("sre-cp-control-plane" "sre-cp-agents")
CUSTOM_GSAS=(sre-copilot-agent)

# If true, delete the old asia-south1 Artifact Registry repo named $AR_REPO
DELETE_OLD_AR="${DELETE_OLD_AR:-true}"

### === HELPERS ===
log(){ echo -e "\033[1;36m[+] $*\033[0m"; }
warn(){ echo -e "\033[1;33m[!] $*\033[0m"; }
note(){ echo -e "\033[0;90m[-] $*\033[0m"; }

require(){
  command -v "$1" >/dev/null 2>&1 || { echo "Missing required tool: $1"; exit 1; }
}

### === PRECHECKS ===
require gcloud
require kubectl

gcloud config set project "$PROJECT_ID" >/dev/null

log "Enabling required APIs (idempotent)…"
gcloud services enable \
  container.googleapis.com \
  artifactregistry.googleapis.com \
  iam.googleapis.com \
  iamcredentials.googleapis.com >/dev/null

### === CLEANUP OLD CLUSTER ===
if gcloud container clusters list --region "$OLD_REGION" --format="value(name)" | grep -qx "$CLUSTER_NAME"; then
  log "Deleting Autopilot cluster '$CLUSTER_NAME' in $OLD_REGION…"
  gcloud container clusters delete "$CLUSTER_NAME" \
    --region "$OLD_REGION" --quiet
else
  note "No cluster named '$CLUSTER_NAME' in $OLD_REGION — skipping delete."
fi

### === OPTIONAL: DELETE CUSTOM GSAs ===
if ((${#CUSTOM_GSAS[@]})); then
  for short in "${CUSTOM_GSAS[@]}"; do
    sa="${short}@${PROJECT_ID}.iam.gserviceaccount.com"
    if gcloud iam service-accounts list --format="value(email)" | grep -qx "$sa"; then
      warn "Deleting custom GSA $sa …"
      gcloud iam service-accounts delete "$sa" --quiet
    else
      note "Custom GSA $sa not found — skipping."
    fi
  done
else
  note "No custom GSAs listed — skipping GSA deletion."
fi

### === OPTIONAL: DELETE OLD ARTIFACT REGISTRY IN asia-south1 ===
if [[ "$DELETE_OLD_AR" == "true" ]]; then
  if gcloud artifacts repositories list --location="$OLD_REGION" \
      --format="value(name)" | grep -qx "$AR_REPO"; then
    warn "Deleting Artifact Registry '$AR_REPO' in $OLD_REGION …"
    gcloud artifacts repositories delete "$AR_REPO" \
      --location="$OLD_REGION" --quiet
  else
    note "Artifact Registry '$AR_REPO' not found in $OLD_REGION — skipping."
  fi
else
  note "Keeping Artifact Registry in $OLD_REGION (DELETE_OLD_AR=false)."
fi

### === CREATE NEW CLUSTER IN us-central1 ===
log "Creating new Autopilot cluster '$CLUSTER_NAME' in $NEW_REGION…"
gcloud container clusters create-auto "$CLUSTER_NAME" \
  --region "$NEW_REGION" \
  --release-channel=regular

log "Fetching kube credentials…"
gcloud container clusters get-credentials "$CLUSTER_NAME" \
  --region "$NEW_REGION" \
  --project "$PROJECT_ID"

log "Verifying nodes…"
kubectl get nodes -o wide

### === CREATE/VERIFY ARTIFACT REGISTRY IN us-central1 ===
if ! gcloud artifacts repositories list --location="$NEW_REGION" \
     --format="value(name)" | grep -qx "$AR_REPO"; then
  log "Creating Artifact Registry '$AR_REPO' in $NEW_REGION (docker)…"
  gcloud artifacts repositories create "$AR_REPO" \
    --repository-format=docker \
    --location="$NEW_REGION" \
    --description="SRE Copilot container images"
else
  note "Artifact Registry '$AR_REPO' already exists in $NEW_REGION — keeping."
fi

REG_PATH="${NEW_REGION}-docker.pkg.dev/${PROJECT_ID}/${AR_REPO}"
log "✅ New registry path: ${REG_PATH}"
log "Done."

