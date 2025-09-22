# SRE Copilot — Cloud Run Demo Mode

This is a **self-contained, no‑cluster demo** of the SRE Copilot control plane. It runs on **Cloud Run**, stores data in a local **SQLite** DB, and ships a tiny UI to showcase Findings and the **Approve & Apply** flow (simulated).

## One‑command deploy
```bash
# Linux/macOS
./scripts/deploy_cloud_run_demo.sh <PROJECT_ID> [REGION] [SERVICE_NAME]
# Windows PowerShell
./scripts/deploy_cloud_run_demo.ps1 -ProjectId <PROJECT_ID> -Region us-central1 -Service sre-copilot-demo
```

The script uses `gcloud run deploy --source .` to build and deploy from `services/control-plane`. It sets `DEMO_MODE=1` automatically.

## Local run (optional)
```bash
cd services/control-plane
pip install -r requirements.txt
uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

## Seeding more demo data
```bash
python scripts/demo_seed.py https://<your-run-url>
```

## What’s included
- FastAPI app with `/api/findings`, `/api/approvals/{id}`, `/api/health`, `/metrics`
- Pre-seeded **demo Findings** on startup
- Jinja2 UI (dark theme) with **Approve & Apply** button (simulated)
- No auth (for demo only). Add Cloud Run IAP / Auth in production.
- Container image built from `services/control-plane/Dockerfile`

## Clean up
```bash
gcloud run services delete sre-copilot-demo --region us-central1
```

## Next steps (production)
- Replace SQLite with Cloud SQL or AlloyDB; set `DATABASE_URL`
- Add auth (IAP or Cloud Run Auth) and per‑user approvals
- Connect agents (MCP + NATS or Pub/Sub) and GKE backends
```