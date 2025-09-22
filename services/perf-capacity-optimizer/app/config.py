import os
from pydantic import BaseSettings
from typing import List, Optional

class Settings(BaseSettings):
    in_cluster: bool = True
    prometheus_url: str = os.getenv("PROMETHEUS_URL", "http://kube-prometheus-stack-prometheus.monitoring:9090")
    prometheus_step: str = os.getenv("PROMETHEUS_STEP", "60s")
    namespaces: List[str] = []
    target_cpu_utilization: int = 70  # HPA target
    min_replicas: int = 2
    max_replicas_default: int = 10
    approval_token: Optional[str] = os.getenv("APPROVAL_TOKEN", None)
    # Metric names / selectors (override via env if needed)
    metric_rps: str = os.getenv("METRIC_RPS", 'sum by (destination_workload, request_operation) (rate(istio_requests_total{reporter="destination"}[5m]))')
    metric_latency_p95: str = os.getenv("METRIC_LAT_P95", 'histogram_quantile(0.95, sum by (le, destination_workload, request_operation) (rate(istio_request_duration_milliseconds_bucket{reporter="destination"}[5m])))')
    metric_errors: str = os.getenv("METRIC_ERRORS", 'sum by (destination_workload, request_operation) (rate(istio_requests_total{reporter="destination", response_code=~"5.."}[5m]))')
    # PVC metrics
    metric_pvc_used: str = 'kubelet_volume_stats_used_bytes'
    metric_pvc_capacity: str = 'kubelet_volume_stats_capacity_bytes'
    # Container metrics
    metric_cpu_rate: str = 'sum by (namespace,pod,container) (rate(container_cpu_usage_seconds_total{image!=""}[5m]))'
    metric_mem_working: str = 'avg by (namespace,pod,container) (container_memory_working_set_bytes{image!=""})'
    metric_cpu_req: str = 'avg by (namespace,pod,container) (kube_pod_container_resource_requests{resource="cpu"})'
    metric_cpu_lim: str = 'avg by (namespace,pod,container) (kube_pod_container_resource_limits{resource="cpu"})'
    metric_mem_req: str = 'avg by (namespace,pod,container) (kube_pod_container_resource_requests{resource="memory"})'
    metric_mem_lim: str = 'avg by (namespace,pod,container) (kube_pod_container_resource_limits{resource="memory"})'
    # Node FS metrics
    metric_node_fs_used: str = 'sum by (node) (node_filesystem_size_bytes{fstype!~"tmpfs|overlay"} - node_filesystem_avail_bytes{fstype!~"tmpfs|overlay", mountpoint="/"})'

def load_settings() -> Settings:
    s = Settings()
    ns_csv = os.getenv("NAMESPACES", "")
    if ns_csv:
        s.namespaces = [x.strip() for x in ns_csv.split(",") if x.strip()]
    return s
