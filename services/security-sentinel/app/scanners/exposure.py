import os, yaml
from typing import List, Dict
from ..clients.k8s import K8sClient

def load_yaml(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except Exception:
        return {}

class ExposureScanner:
    def __init__(self, k: K8sClient):
        self.k = k
        self.allowed = load_yaml("/app/policies/allowed_exposures.yaml")

    def _allowed(self, kind: str, ns: str, name: str) -> bool:
        key = f"{ns}/{name}"
        return key in (self.allowed.get(kind, []) or [])

    def audit(self, namespaces: List[str]) -> Dict:
        violations = []
        ns_list = namespaces or [ns.metadata.name for ns in self.k.core.list_namespace().items]

        # Services
        for svc in self.k.list_services():
            ns = svc.metadata.namespace or "default"
            if namespaces and ns not in ns_list:
                continue
            t = (svc.spec.type or "ClusterIP").upper()
            is_public = t in ("LOADBALANCER", "NODEPORT")
            # ExternalIPs or externalTrafficPolicy can also be risky
            has_external_ips = bool(svc.spec.external_i_ps or svc.spec.external_ips)
            if is_public or has_external_ips:
                if not self._allowed("Service", ns, svc.metadata.name):
                    violations.append({
                        "kind": "Service",
                        "name": svc.metadata.name,
                        "namespace": ns,
                        "reason": f"Type={t}, externalIPs={has_external_ips}",
                        "suggestion": "Switch to ClusterIP; place behind internal Ingress; add NetworkPolicy to restrict."
                    })

        # Ingresses
        for ing in self.k.list_ingresses():
            ns = ing.metadata.namespace or "default"
            if namespaces and ns not in ns_list:
                continue
            # Hosts with public wildcards or no TLS
            rules = ing.spec.rules or []
            tls = ing.spec.tls or []
            has_tls = len(tls) > 0
            public_host = any(r.host and r.host not in ("localhost", "127.0.0.1") for r in rules)
            if public_host and not self._allowed("Ingress", ns, ing.metadata.name):
                reason = "Public host"
                if not has_tls:
                    reason += ", missing TLS"
                violations.append({
                    "kind": "Ingress",
                    "name": ing.metadata.name,
                    "namespace": ns,
                    "reason": reason,
                    "suggestion": "Use private ingress or IAP; configure TLS; restrict with NetworkPolicy."
                })

        # NetworkPolicies presence per namespace
        ns_set = set(ns_list)
        ns_with_np = set([np.metadata.namespace for np in self.k.list_network_policies()])
        for ns in ns_set:
            if ns not in ns_with_np:
                violations.append({
                    "kind": "Namespace",
                    "name": ns,
                    "namespace": ns,
                    "reason": "Missing NetworkPolicy",
                    "suggestion": "Add default deny egress/ingress NetworkPolicies and open only required paths."
                })

        return {"violations": violations, "summary": {"total": len(violations)}}
