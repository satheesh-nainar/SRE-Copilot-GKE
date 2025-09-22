
import os
import json
from typing import List, Optional
from pydantic import BaseModel, Field

try:
    from google.cloud import container_v1
except Exception:
    container_v1 = None

class NodePoolInfo(BaseModel):
    name: str
    version: str
    maxSurge: int = 1
    maxUnavailable: int = 0
    nodeCount: int = 0
    management_auto_upgrade: bool = False
    labels: dict = Field(default_factory=dict)

class ClusterInfo(BaseModel):
    project: str
    location: str
    name: str
    currentMasterVersion: Optional[str] = None
    releaseChannel: Optional[str] = None

class GKEClient:
    def __init__(self, project: str, location: str, cluster: str, use_mock: bool = False, fake_json_path: str = ""):
        self.project = project
        self.location = location
        self.cluster = cluster
        self.use_mock = use_mock or not container_v1
        self.fake_json_path = fake_json_path

        self._client = None
        if not self.use_mock and container_v1:
            self._client = container_v1.ClusterManagerClient()

    def _cluster_ref(self):
        return f"projects/{self.project}/locations/{self.location}/clusters/{self.cluster}"

    def get_cluster_info(self) -> ClusterInfo:
        if self.use_mock:
            return ClusterInfo(project=self.project, location=self.location, name=self.cluster, currentMasterVersion="1.29.6-gke.1124000", releaseChannel="regular")
        assert self._client, "GKE client not initialized"
        resp = self._client.get_cluster(name=self._cluster_ref())
        return ClusterInfo(
            project=self.project, location=self.location, name=self.cluster,
            currentMasterVersion=resp.current_master_version,
            releaseChannel=(resp.release_channel.channel.name if resp.release_channel else None)
        )

    def list_node_pools(self) -> List[NodePoolInfo]:
        if self.use_mock:
            if self.fake_json_path and os.path.exists(self.fake_json_path):
                with open(self.fake_json_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                pools = []
                for p in data.get("nodePools", []):
                    pools.append(NodePoolInfo(**p))
                return pools

            # Default mock
            return [
                NodePoolInfo(name="web-pool", version="1.29.6-gke.1124000", maxSurge=1, maxUnavailable=0, nodeCount=3),
                NodePoolInfo(name="backend-pool", version="1.29.6-gke.1124000", maxSurge=1, maxUnavailable=0, nodeCount=4),
            ]
        assert self._client, "GKE client not initialized"
        resp = self._client.list_node_pools(parent=self._cluster_ref())
        out: List[NodePoolInfo] = []
        for np in resp.node_pools:
            surge = 1
            unavail = 0
            if np.upgrade_settings:
                surge = np.upgrade_settings.max_surge
                unavail = np.upgrade_settings.max_unavailable
            out.append(NodePoolInfo(
                name=np.name,
                version=np.version,
                maxSurge=surge,
                maxUnavailable=unavail,
                nodeCount=np.initial_node_count or 0,
                management_auto_upgrade=(np.management.auto_upgrade if np.management else False),
                labels={},
            ))
        return out
