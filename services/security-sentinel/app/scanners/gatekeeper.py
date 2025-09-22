import os, yaml
from typing import Dict, List
from ..clients.k8s import K8sClient

def load_yaml(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}

class GatekeeperPlanner:
    def __init__(self, k: K8sClient):
        self.k = k
        self.templates_dir = "/app/gatekeeper/templates"
        self.constraints_dir = "/app/gatekeeper/constraints"

    def _load_templates(self):
        out = []
        if not os.path.isdir(self.templates_dir):
            return out
        for fn in os.listdir(self.templates_dir):
            if fn.endswith(".yaml"):
                with open(os.path.join(self.templates_dir, fn), "r", encoding="utf-8") as f:
                    out.append(yaml.safe_load(f))
        return out

    def _load_constraints(self):
        out = []
        if not os.path.isdir(self.constraints_dir):
            return out
        for fn in os.listdir(self.constraints_dir):
            if fn.endswith(".yaml"):
                with open(os.path.join(self.constraints_dir, fn), "r", encoding="utf-8") as f:
                    out.append(yaml.safe_load(f))
        return out

    def generate_plan(self):
        templates = self._load_templates()
        constraints = self._load_constraints()

        # Phases: audit (dryrun), optional warn, enforce (deny)
        phases = []
        # Phase 0: Audit (dryrun)
        audit_constraints = []
        for c in constraints:
            c0 = yaml.safe_load(yaml.safe_dump(c))
            c0.setdefault("spec", {}).setdefault("enforcementAction", "dryrun")
            audit_constraints.append(c0)
        phases.append({"name": "phase-0-audit", "description": "Collect violations without blocking", "constraints": audit_constraints})

        # Phase 1: Warn (if supported by GK version; else keep dryrun)
        warn_constraints = []
        for c in constraints:
            c1 = yaml.safe_load(yaml.safe_dump(c))
            c1.setdefault("spec", {}).setdefault("enforcementAction", "warn")
            warn_constraints.append(c1)
        phases.append({"name": "phase-1-warn", "description": "Emit warnings in admission but do not block", "constraints": warn_constraints})

        # Phase 2: Enforce (deny)
        enforce_constraints = []
        for c in constraints:
            c2 = yaml.safe_load(yaml.safe_dump(c))
            c2.setdefault("spec", {}).setdefault("enforcementAction", "deny")
            enforce_constraints.append(c2)
        phases.append({"name": "phase-2-enforce", "description": "Block violating resources", "constraints": enforce_constraints})

        return {"templates": templates, "phases": phases}
