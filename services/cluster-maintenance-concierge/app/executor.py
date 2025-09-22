
from typing import List, Dict
from .planner import PlanResult
from .gke_client import ClusterInfo

def generate_upgrade_commands(cluster: ClusterInfo, plan: PlanResult) -> List[str]:
    # Build gcloud commands per pool with surge/unavailable and optional target version pins
    cmds: List[str] = []
    base = f"gcloud container clusters upgrade {cluster.name} --location {cluster.location} --project {cluster.project}"
    if plan.desiredControlPlaneVersion:
        cmds.append(f"{base} --master --cluster-version {plan.desiredControlPlaneVersion}")
    else:
        cmds.append(f"{base} --master")  # upgrade control plane to latest in channel

    for p in plan.pools:
        pool_cmd = f"{base} --node-pool {p.name} --max-surge-upgrade {p.suggestedMaxSurge} --max-unavailable-upgrade {p.suggestedMaxUnavailable}"
        if p.targetVersion and p.targetVersion != p.currentVersion:
            pool_cmd += f" --cluster-version {p.targetVersion}"
        cmds.append(pool_cmd)
    return cmds
