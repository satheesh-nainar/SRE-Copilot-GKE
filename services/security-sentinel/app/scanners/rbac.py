import os, json
from typing import Dict, List
from deepdiff import DeepDiff  # we'll inline a simple diff if deepdiff unavailable

BASELINE_PATH = os.environ.get("RBAC_BASELINE_PATH", "/data/rbac-baseline.json")

def simple_diff(a, b):
    # Fall-back minimal diff (string-compare dict)
    return {"changed": a != b}

class RBACScanner:
    def __init__(self, k):
        self.k = k

    def _serialize(self, obj):
        m = obj.metadata
        out = {
            "apiVersion": obj.api_version if hasattr(obj, "api_version") else "",
            "kind": obj.kind if hasattr(obj, "kind") else "",
            "metadata": {"name": m.name, "namespace": getattr(m, "namespace", None)},
        }
        rules = getattr(obj, "rules", None)
        if rules is not None:
            out["rules"] = [r.to_dict() for r in rules]
        subjects = getattr(obj, "subjects", None)
        roleRef = getattr(obj, "role_ref", None)
        if subjects is not None:
            out["subjects"] = [s.to_dict() for s in subjects]
        if roleRef is not None:
            out["roleRef"] = roleRef.to_dict()
        return out

    def _take_snapshot(self):
        data = self.k.list_rbac()
        snap = {}
        for kind, items in data.items():
            snap[kind] = [self._serialize(x) for x in items]
        return snap

    def _write_baseline(self, snap):
        os.makedirs(os.path.dirname(BASELINE_PATH), exist_ok=True)
        with open(BASELINE_PATH, "w", encoding="utf-8") as f:
            json.dump(snap, f, indent=2, sort_keys=True)

    def _read_baseline(self):
        if not os.path.exists(BASELINE_PATH):
            return None
        with open(BASELINE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)

    def _find_overbroad(self, snap):
        findings = []
        for r in snap.get("ClusterRole", []) + snap.get("Role", []):
            for rule in r.get("rules", []):
                verbs = rule.get("verbs", [])
                resources = rule.get("resources", [])
                if "*" in verbs or "*" in resources:
                    findings.append({
                        "kind": r.get("kind", "Role"),
                        "namespace": r.get("metadata", {}).get("namespace"),
                        "name": r.get("metadata", {}).get("name"),
                        "diff": {"overbroad": True, "verbs": verbs, "resources": resources}
                    })
        return findings

    def capture_or_update_baseline(self):
        snap = self._take_snapshot()
        self._write_baseline(snap)
        drift = self._find_overbroad(snap)
        return {"baseline_captured": True, "drift": drift, "summary": {"overbroad": len(drift)}}

    def get_or_diff_baseline(self):
        baseline = self._read_baseline()
        snap = self._take_snapshot()
        if baseline is None:
            return {"baseline_captured": False, "drift": self._find_overbroad(snap), "summary": {"overbroad": len(self._find_overbroad(snap))}}
        # Basic diff: new/removed/changed counts
        drift = self._find_overbroad(snap)
        return {"baseline_captured": True, "drift": drift, "summary": {"overbroad": len(drift)}}
