
# Security
- No privileged pods; default-deny NetworkPolicy in `agent-system`.
- Workload Identity for cloud APIs; keys avoided.
- Images signed with cosign; Trivy scan in CI.
- RBAC reader ClusterRole + minimal writers in agent charts (applier SA pattern).
