import os, json
from kubernetes import client, config
from kubernetes.client import ApiException
from typing import List, Dict

class K8sClient:
    def __init__(self):
        try:
            config.load_incluster_config()
        except Exception:
            config.load_kube_config()
        self.core = client.CoreV1Api()
        self.net = client.NetworkingV1Api()
        self.rbac = client.RbacAuthorizationV1Api()
        # Gateway API optional
        try:
            self.gw = client.ApiClient()
        except Exception:
            self.gw = None

    def list_unique_images(self, namespaces: List[str]) -> List[Dict]:
        ns_list = namespaces or [ns.metadata.name for ns in self.core.list_namespace().items]
        seen = set()
        out = []
        for ns in ns_list:
            pods = self.core.list_namespaced_pod(ns).items
            for p in pods:
                for c in (p.spec.containers or []):
                    img = c.image
                    key = (ns, img)
                    if key not in seen:
                        seen.add(key)
                        out.append({"namespace": ns, "image": img})
        return out

    def list_services(self, ns: str | None = None):
        if ns:
            return self.core.list_namespaced_service(ns).items
        return self.core.list_service_for_all_namespaces().items

    def list_ingresses(self, ns: str | None = None):
        if ns:
            return self.net.list_namespaced_ingress(ns).items
        return self.net.list_ingress_for_all_namespaces().items

    def list_network_policies(self, ns: str | None = None):
        try:
            if ns:
                return self.net.list_namespaced_network_policy(ns).items
            return self.net.list_network_policy_for_all_namespaces().items
        except Exception:
            return []

    def list_rbac(self):
        cr = self.rbac.list_cluster_role().items
        crb = self.rbac.list_cluster_role_binding().items
        roles = self.rbac.list_role_for_all_namespaces().items
        rbs = self.rbac.list_role_binding_for_all_namespaces().items
        return {"ClusterRole": cr, "ClusterRoleBinding": crb, "Role": roles, "RoleBinding": rbs}

    def list_service_accounts(self, ns: str | None = None):
        if ns:
            return self.core.list_namespaced_service_account(ns).items
        return self.core.list_service_account_for_all_namespaces().items
