
from typing import List, Dict, Optional
from pydantic import BaseModel, Field
from datetime import datetime, timedelta
import pytz

from .gke_client import NodePoolInfo, ClusterInfo
from .k8s_analyzer import WorkloadRisk

class PlanOptions(BaseModel):
    desired_cp: Optional[str] = None
    desired_node: Optional[str] = None
    per_pool_overrides: Dict[str, Dict] = Field(default_factory=dict)
    time_per_node_min: int = 8
    respect_windows: bool = True

class PoolPlan(BaseModel):
    name: str
    currentVersion: str
    targetVersion: Optional[str]
    suggestedMaxSurge: int
    suggestedMaxUnavailable: int
    nodeCount: int
    estimatedMinutes: int
    risks: List[str] = Field(default_factory=list)

class PlanResult(BaseModel):
    desiredControlPlaneVersion: Optional[str] = None
    pools: List[PoolPlan] = Field(default_factory=list)
    totalEstimatedMinutes: int = 0
    maintenanceWindowOk: bool = True
    nextWindowStart: Optional[str] = None
    nextWindowEnd: Optional[str] = None

class UpgradePlanner:
    def __init__(self, ops_cfg: dict):
        self.ops_cfg = ops_cfg or {}
        self.tz = pytz.timezone(self.ops_cfg.get("timezone", "UTC"))

    def _within_window(self, now: datetime) -> tuple[bool, Optional[datetime], Optional[datetime]]:
        windows = self.ops_cfg.get("maintenance_windows", [])
        if not windows:
            return True, None, None
        # Windows: list of {day_of_week: [0-6 Mon=0], start: "HH:MM", end: "HH:MM"}
        dow = now.weekday()
        for w in windows:
            if w.get("day_of_week") == dow:
                s_h, s_m = [int(x) for x in w["start"].split(":")]
                e_h, e_m = [int(x) for x in w["end"].split(":")]
                start = now.replace(hour=s_h, minute=s_m, second=0, microsecond=0)
                end = now.replace(hour=e_h, minute=e_m, second=0, microsecond=0)
                if start <= now <= end:
                    return True, start, end
                if now < start:
                    return False, start, end
        # find next window (first in future)
        future = []
        for w in windows:
            s_h, s_m = [int(x) for x in w["start"].split(":")]
            e_h, e_m = [int(x) for x in w["end"].split(":")]
            delta_days = (w["day_of_week"] - dow) % 7
            start = now.replace(hour=s_h, minute=s_m, second=0, microsecond=0) + timedelta(days=delta_days)
            end = now.replace(hour=e_h, minute=e_m, second=0, microsecond=0) + timedelta(days=delta_days)
            if start > now:
                future.append((start, end))
        if future:
            future.sort(key=lambda x: x[0])
            return False, future[0][0], future[0][1]
        return True, None, None

    def build_plan(self, cluster: ClusterInfo, nodepools: List[NodePoolInfo], risks: List[WorkloadRisk], options: PlanOptions) -> PlanResult:
        now = datetime.now(self.tz)
        mw_ok, w_start, w_end = self._within_window(now) if options.respect_windows else (True, None, None)

        # Collate risks by pool (simple: attach all risks as global list for display)
        risk_msgs = [f"{r.namespace}/{r.workload} [{r.kind}]: {r.level} - {r.reason}" for r in risks]

        pools: List[PoolPlan] = []
        total_minutes = 0
        for np in nodepools:
            overrides = options.per_pool_overrides.get(np.name, {})
            target_ver = overrides.get("targetVersion") or options.desired_node or np.version
            # Heuristics for surge/unavailable based on risks and node count
            risky = any("BLOCKER" in m or "HIGH" in m for m in risk_msgs)
            if risky or np.nodeCount <= 2:
                sug_unavail = 0
                sug_surge = max(1, np.maxSurge)
            else:
                # allow some unavailability if replicas/PDBs likely safe
                sug_unavail = min(1, max(0, np.maxUnavailable))
                sug_surge = max(1, np.maxSurge)

            est = max(1, np.nodeCount) * options.time_per_node_min  # naive estimate

            pools.append(PoolPlan(
                name=np.name,
                currentVersion=np.version,
                targetVersion=target_ver,
                suggestedMaxSurge=sug_surge,
                suggestedMaxUnavailable=sug_unavail,
                nodeCount=np.nodeCount,
                estimatedMinutes=est,
                risks=risk_msgs
            ))
            total_minutes += est

        return PlanResult(
            desiredControlPlaneVersion=options.desired_cp,
            pools=pools,
            totalEstimatedMinutes=total_minutes,
            maintenanceWindowOk=mw_ok,
            nextWindowStart=(w_start.isoformat() if w_start else None),
            nextWindowEnd=(w_end.isoformat() if w_end else None),
        )
