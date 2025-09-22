
# OPERATIONS – Maintenance Windows & Execution Policy

Define cluster maintenance windows and execution rules for upgrades. This file is referenced by the Cluster Maintenance Concierge.
Mount as a ConfigMap at `/config/ops.yaml`.

## Example `/config/ops.yaml`

```yaml
timezone: "Asia/Kolkata"
maintenance_windows:
  # day_of_week: Monday=0 ... Sunday=6
  - day_of_week: 6
    start: "02:00"
    end: "06:00"
  - day_of_week: 0
    start: "02:00"
    end: "06:00"
```

## Guidance
- Prefer **low-traffic** windows.
- For pools with many single-replica workloads or strict PDBs, Concierge will suggest `maxUnavailable=0`.
- If `/preview` flags **BLOCKER** risks, scale replicas or relax PDBs **before** upgrades.
- Use `/execute` in **dry-run** to collect commands and submit them through the control-plane approval flow.
