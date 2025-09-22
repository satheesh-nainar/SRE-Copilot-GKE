# CI/CD & Release Guide

This repo wires **GitHub Actions** for build, scan, sign, push (per `services/*`), Helm chart release, and GKE deployment with **Workload Identity Federation (WIF)**. It also provides an **approval gate** via `scripts/kubectl_ai_apply.sh`.

## Workflows Overview
- **.github/workflows/build.yml** — For each service under `services/*` that has a `Dockerfile`:
  - Runs unit tests (best-effort).
  - Builds Docker images with Buildx and pushes to **Artifact Registry (GAR)**.
  - Scans with **Trivy** (fails on `HIGH,CRITICAL`).
  - Signs images with **Cosign (keyless OIDC)**.
  - Publishes SBOMs via **Syft** as build artifacts.
- **.github/workflows/release.yml** — On Git tags `v*`:
  - Lints & packages `deploy/helm/sre-copilot`.
  - Pushes Helm chart to **Artifact Registry (OCI)**.
  - Publishes chart SBOM artifact.
- **.github/workflows/deploy.yml** — Manual deploy:
  - Authenticates to GCP via **WIF**.
  - Fetches GKE credentials and runs `helm upgrade --install` (atomic).
  - You choose `environment` (values file), release name and namespace.

## Required Google Cloud setup

1. **Enable APIs**
   ```bash
   gcloud services enable          artifactregistry.googleapis.com          container.googleapis.com          iamcredentials.googleapis.com
   ```

2. **Create Artifact Registry repositories**
   - **Docker** repo (for images): `sre-copilot` (format: `docker`), region **GAR_LOCATION** (e.g., `asia-south1`)
   - **Helm** repo (for charts): `helm` (format: `helm`), same region
   ```bash
   gcloud artifacts repositories create sre-copilot          --repository-format=docker --location=asia-south1 --description="SRE Copilot images"

   gcloud artifacts repositories create helm          --repository-format=helm --location=asia-south1 --description="SRE Copilot helm charts"
   ```

3. **Service Account for CI/CD**
   ```bash
   export PROJECT_ID=<your-project>
   export CI_SA=gh-ci-cd@${PROJECT_ID}.iam.gserviceaccount.com

   gcloud iam service-accounts create gh-ci-cd --display-name="GitHub CI/CD SA"
   ```

   Grant minimum roles:
   ```bash
   gcloud projects add-iam-policy-binding $PROJECT_ID          --member="serviceAccount:$CI_SA" --role="roles/artifactregistry.writer"

   gcloud projects add-iam-policy-binding $PROJECT_ID          --member="serviceAccount:$CI_SA" --role="roles/container.developer"

   # Needed for WIF token exchange
   gcloud projects add-iam-policy-binding $PROJECT_ID          --member="serviceAccount:$CI_SA" --role="roles/iam.serviceAccountTokenCreator"
   ```

4. **Workload Identity Federation (GitHub → GCP)**
   - Create a **Workload Identity Pool** and **Provider** that trusts GitHub's OIDC:
     ```bash
     gcloud iam workload-identity-pools create github-pool            --project="$PROJECT_ID" --location="global" --display-name="GitHub OIDC Pool"

     gcloud iam workload-identity-pools providers create-oidc github-provider            --project="$PROJECT_ID" --location="global" --workload-identity-pool="github-pool"            --display-name="GitHub Provider"            --issuer-uri="https://token.actions.githubusercontent.com"            --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref"
     ```
   - Bind the provider to your CI service account (scoped to your repo):
     ```bash
     gcloud iam service-accounts add-iam-policy-binding "$CI_SA"            --role roles/iam.workloadIdentityUser            --member "principalSet://iam.googleapis.com/projects/$(gcloud projects describe $PROJECT_ID --format='value(projectNumber)')/locations/global/workloadIdentityPools/github-pool/attribute.repository/<owner>/<repo>"
     ```

   Record these for GitHub **secrets**:
   - `GCP_PROJECT_ID` — your project ID
   - `GCP_WIF_PROVIDER` — `projects/<NUM>/locations/global/workloadIdentityPools/github-pool/providers/github-provider`
   - `GCP_WIF_SERVICE_ACCOUNT` — `$CI_SA`
   - `GAR_LOCATION` — e.g. `asia-south1`
   - `GAR_REPO` — e.g. `sre-copilot`
   - `HELM_REGISTRY` — e.g. `asia-south1-docker.pkg.dev/<PROJECT_ID>/helm`
   - `CLUSTER_NAME` — your GKE cluster
   - `CLUSTER_LOCATION` — region or zone of the cluster

5. **Cluster RBAC for deployments**
   The CI service account authenticates to GKE via gcloud; Kubernetes RBAC must allow it to act.
   On the cluster, grant namespace-scoped admin to the Google identity (adjust to least-privilege later):
   ```bash
   kubectl create clusterrolebinding gh-ci-admin          --clusterrole=cluster-admin          --user="$(gcloud config get-value account)"
   ```

## Local deployment
Use the helper:
```bash
scripts/deploy_gke.sh <PROJECT_ID> <CLUSTER_NAME> <REGION_OR_ZONE> [ENV=dev] [RELEASE_NAME] [NAMESPACE]
```

## Approval Mode with kubectl-ai
- `scripts/kubectl_ai_apply.sh` explains manifests using **kubectl-ai** if present; otherwise it prints a heuristic summary.
- It always shows `kubectl diff`.
- It **requires approval** via `--approve` or `APPROVED=true`.
- Use `--server-side` to apply with SSA.

## Security notes
- Image signing uses **Cosign keyless** with GitHub OIDC. Verify with:
  ```bash
  cosign verify --certificate-identity-regexp "https://github.com/.+"                     --certificate-oidc-issuer "https://token.actions.githubusercontent.com"                     <IMAGE_REF>
  ```
- Trivy fails the build on `HIGH,CRITICAL` vulnerabilities. Tune in `build.yml` if needed.
- SBOMs are published as artifacts to aid SCA and audit.
