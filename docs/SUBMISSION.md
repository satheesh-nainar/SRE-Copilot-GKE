# SRE-Copilot for GKE — Devpost Submission

> **One‑liner:** Agentic AI add‑on for **Online Boutique** on **GKE** — observe → propose → safe‑apply.

## Quick Judge Links
- **Hosted Demo (Cloud Run):** https://YOUR-CLOUD-RUN-URL
- **Demo Video (≤ 3 min, Public):** https://YOUR-VIDEO-URL
- **Public Repository:** https://github.com/YOUR-ORG/SRE-Copilot-GKE
- **Architecture Diagram (PNG):** ./diagrams/SRE-Copilot-Architecture.png

## Summary
SRE‑Copilot adds a layer of specialized **AI agents** to the **Online Boutique** microservices app on **Google Kubernetes Engine (GKE)**. It continuously **observes** cluster & app signals, **proposes** safe remediations in a web dashboard, and executes changes **only after explicit human approval**. The base app is not modified; agents call existing service APIs and Kubernetes/GKE control‑plane APIs.

## Features & Functionality
- **API Change Guardian** — detects schema drift & backward‑compat risks; executes **shadow calls**; drafts versioned rollout (/v2) and canary steps.
- **Performance & Capacity Optimizer** — right‑sizes requests/limits; suggests **HPA/VPA**; ranks hot endpoints; forecasts **PVC/Node time‑to‑full**.
- **Cluster Maintenance Concierge** — plans **surge upgrades** per node pool; previews disruption vs **PDBs/affinities/taints**; schedules maintenance windows.
- **Security Sentinel** — flags image vulns (Trivy), **RBAC drift**, public exposure, and **Workload Identity** gaps; emits Gatekeeper policies with phased rollout.
- **Control Plane (Coordinator + Dashboard)** — orchestrates agents, renders diffs, and uses **Gemini** to explain/justify recommendations. “Approve & Apply” integrates **kubectl‑ai** with dry‑run guardrails.

## Technologies Used
- **Required:** **GKE Autopilot**, **Gemini** (Google AI) for analysis and plan generation.
- **Optional (used):** **MCP** adapters for service schemas; **A2A** patterns for inter‑agent workflows; **kubectl‑ai** for gated apply; **Gemini CLI** for local prompt iteration.
- **Signals/Telemetry:** Managed Prometheus, Kube State Metrics, cAdvisor, Envoy/ASM access logs (optional).
- **CI/CD:** GitHub Actions (Trivy, SBOM, cosign, Helm OCI packaging).

## Other Data Sources
- Container registries (Artifact Registry), cluster metrics via Prometheus, Online Boutique service APIs via MCP adapters.

## Findings & Learnings
- Agentic flow is most reliable as **continuous read‑only analysis → human approval → idempotent apply**.
- Autopilot + surge upgrades + good PDBs enable **zero‑downtime** rollouts when pre‑validated by agents.
- MCP adapters allow swapping **Online Boutique** with **Bank of Anthos** later without redesign.

## Region & Category
- **Region:** Asia Pacific (India).
- **Challenge category:** Enhance Online Boutique with agentic AI on **GKE** (single category).

## Compliance (✔ checklist)
- English-only written materials; video ≤ 3 minutes; **Public** visibility.
- No third‑party logos/marks; privacy‑safe synthetic data in demo.
- Code is original and/or properly licensed (Apache‑2.0 recommended).

## How to Judge Quickly
1) Open the Hosted Demo → click **API Change Guardian → Diff → Approve (dry‑run)**.  
2) Open **Performance Optimizer** → review HPA suggestion → **Explain** (Gemini) → **Approve (dry‑run)**.  
3) Open **Maintenance Concierge** → view **surge plan + disruption preview**.  
4) Open **Security Sentinel** → see **Trivy** + **NetworkPolicy** proposal + **WIF** check.

---

### Links (fill in before submitting)
- Hosted URL: https://YOUR-CLOUD-RUN-URL
- Video URL: https://YOUR-VIDEO-URL
- Repo URL: https://github.com/YOUR-ORG/SRE-Copilot-GKE
- Blog (optional): https://medium.com/@you/how-we-built-sre-copilot-for-gke
- Social (optional): https://x.com/you/status/… (use #GKEHackathon #GKETurns10)
