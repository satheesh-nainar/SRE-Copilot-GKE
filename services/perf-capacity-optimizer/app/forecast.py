from typing import List, Optional
import time, math
import numpy as np
from .models import PVCForecast
from .config import Settings
from .prom import PromClient

class NodeFsForecast:
    def __init__(self, node: str, used_series, timestamps):
        self.node = node
        self.ttf_hours = None
        if len(used_series) >= 3:
            self.ttf_hours = self._ttf_linear(used_series, timestamps)

    def _ttf_linear(self, used, ts):
        # Fit slope; time in seconds; predict when used hits capacity? Here we only have used. Assume capacity is last known + avail metric in config in future.
        # Placeholder: compute slope and extrapolate to some upper bound; return None if slope <= 0
        x = np.array(ts, dtype=float)
        y = np.array(used, dtype=float)
        slope, intercept = np.polyfit(x, y, 1)
        if slope <= 0:
            return None
        # Assume 95% capacity threshold as proxy target (y_target)
        y_target = y[-1] * 1.05
        t_target = (y_target - intercept) / slope
        delta = max(0, t_target - x[-1])
        return delta / 3600.0

async def forecast_pvc_ttf(prom: PromClient, namespace: Optional[str], settings: Settings) -> List[PVCForecast]:
    # Pull last 24h usage and capacity, compute slope -> TTF in hours. Categorize into buckets.
    end = time.time()
    start = end - 24*3600
    ns_sel = f'{{namespace="{namespace}"}}' if namespace else "{namespace!=''}"
    used_q = f'{settings.metric_pvc_used}{ns_sel}'
    cap_q  = f'{settings.metric_pvc_capacity}{ns_sel}'
    used_res = await prom.range(used_q, start, end, step="5m")
    cap_res = await prom.instant(cap_q)

    # Build maps
    cap_map = {}
    for r in cap_res.get("data", {}).get("result", []):
        m = r["metric"]
        ns = m.get("namespace","")
        pvc = m.get("persistentvolumeclaim","")
        cap_map[(ns,pvc)] = int(float(r["value"][1]))

    items = []
    for r in used_res.get("data", {}).get("result", []):
        m = r["metric"]
        ns = m.get("namespace","")
        pvc = m.get("persistentvolumeclaim","")
        vals = r.get("values", [])
        if not vals:
            continue
        ts = [float(t) for t, _ in vals]
        ys = [float(v) for _, v in vals]
        # Linear fit
        x = np.array(ts, dtype=float)
        y = np.array(ys, dtype=float)
        slope, intercept = np.polyfit(x, y, 1)
        cap = cap_map.get((ns,pvc), int(y[-1]*1.2))
        ttf_hours = None
        if slope > 0:
            t_target = (cap - intercept) / slope
            delta = t_target - x[-1]
            if delta > 0 and math.isfinite(delta):
                ttf_hours = delta/3600.0
        bucket = "green"
        if ttf_hours is not None:
            if ttf_hours < 24: bucket = "red"
            elif ttf_hours < 72: bucket = "amber"
            elif ttf_hours < 168: bucket = "yellow"
        items.append(PVCForecast(namespace=ns, pvc=pvc, capacity_bytes=cap, used_bytes=int(y[-1]), ttf_hours=ttf_hours, bucket=bucket))
    # Sort by bucket severity
    items.sort(key=lambda i: {"red":0,"amber":1,"yellow":2,"green":3}[i.bucket])
    return items
