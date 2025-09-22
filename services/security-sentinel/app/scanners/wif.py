from typing import List
from ..clients.k8s import K8sClient

WIF_ANNOT = "iam.gke.io/gcp-service-account"

class WIFChecker:
    def __init__(self, k: K8sClient):
        self.k = k

    def audit(self) -> List[dict]:
        out = []
        sas = self.k.list_service_accounts()
        for sa in sas:
            ns = sa.metadata.namespace or "default"
            name = sa.metadata.name
            ann = (sa.metadata.annotations or {}).get(WIF_ANNOT)
            if not ann:
                out.append({
                    "namespace": ns,
                    "service_account": name,
                    "issue": "Missing Workload Identity annotation",
                    "recommendation": f"Annotate SA with '{WIF_ANNOT}: <gsa-name>@<project>.iam.gserviceaccount.com' and bind minimal IAM roles to the GSA."
                })
        return out
