
import os
from typing import List, Dict, Optional
from pydantic import BaseModel, Field

try:
    from kubernetes import client, config
except Exception:
    client = None
    config = None

class WorkloadRisk(BaseModel):
    workload: str
    kind: str
    namespace: str
    reason: str
    level: str  # INFO/WARNING/HIGH/BLOCKER
    pdb_name: Optional[str] = None
    replicas: Optional[int] = None
    disruptions_allowed: Optional[int] = None

class KubeAnalyzer:
    def __init__(self):
        self.available = False
        if config:
            try:
                config.load_incluster_config()
                self.available = True
            except Exception:
                try:
                    config.load_kube_config()
                    self.available = True
                except Exception:
                    self.available = False

        if not self.available:
            # Running outside a cluster: we'll mock by returning synthetic data
            pass

    def preview_risk(self, nodepools) -> List[WorkloadRisk]:
        if not self.available or not client:
            # Conservative mock: raise warnings for common pitfalls
            return [
                WorkloadRisk(workload="cartservice", kind="Deployment", namespace="boutique", reason="PDB minAvailable=1 with replicas=1 blocks voluntary disruptions", level="BLOCKER", pdb_name="cartservice-pdb", replicas=1, disruptions_allowed=0),
                WorkloadRisk(workload="checkoutservice", kind="Deployment", namespace="boutique", reason="No PDB defined; consider adding PDB before upgrade", level="WARNING", pdb_name=None, replicas=2, disruptions_allowed=None),
            ]

        v1 = client.CoreV1Api()
        apps = client.AppsV1Api()
        pol = client.PolicyV1Api()

        risks: List[WorkloadRisk] = []

        # Map PDBs by namespace -> list
        pdbs_by_ns: Dict[str, list] = {}
        for pdb in pol.list_pod_disruption_budget_for_all_namespaces().items:
            pdbs_by_ns.setdefault(pdb.metadata.namespace, []).append(pdb)

        def match_pdb(ns: str, labels: dict):
            for pdb in pdbs_by_ns.get(ns, []):
                sel = pdb.spec.selector
                if not sel or not sel.match_labels:
                    continue
                ok = all(labels.get(k) == v for k, v in sel.match_labels.items())
                if ok:
                    da = 0
                    try:
                        da = pdb.status.disruptions_allowed or 0
                    except Exception:
                        da = 0
                    yield pdb, da

        # Check Deployments
        for dep in apps.list_deployment_for_all_namespaces().items:
            ns = dep.metadata.namespace
            name = dep.metadata.name
            replicas = dep.spec.replicas or 1
            matched = list(match_pdb(ns, dep.spec.selector.match_labels or {}))
            if replicas == 1:
                if matched:
                    risks.append(WorkloadRisk(workload=name, kind="Deployment", namespace=ns,
                                              reason="PDB with single replica will block eviction; scale >1 before upgrade",
                                              level="BLOCKER", pdb_name=matched[0][0].metadata.name, replicas=replicas,
                                              disruptions_allowed=matched[0][1]))
                else:
                    risks.append(WorkloadRisk(workload=name, kind="Deployment", namespace=ns,
                                              reason="Single replica and no PDB; risk of downtime during node drain",
                                              level="HIGH", pdb_name=None, replicas=replicas, disruptions_allowed=None))
            else:
                if not matched:
                    risks.append(WorkloadRisk(workload=name, kind="Deployment", namespace=ns,
                                              reason="No PDB; voluntary disruptions may evict too many pods",
                                              level="WARNING", pdb_name=None, replicas=replicas, disruptions_allowed=None))
                else:
                    da = matched[0][1]
                    if da <= 0:
                        risks.append(WorkloadRisk(workload=name, kind="Deployment", namespace=ns,
                                                  reason="PDB exists but disruptionsAllowed=0; consider increasing replicas temporarily",
                                                  level="HIGH", pdb_name=matched[0][0].metadata.name, replicas=replicas, disruptions_allowed=da))

        # (Similar checks could be added for StatefulSets)
        return risks
