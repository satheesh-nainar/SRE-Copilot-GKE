
from prometheus_client import Counter, Histogram

FINDINGS_CREATED = Counter("copilot_findings_created_total", "Findings created", ["kind"])
APPROVALS = Counter("copilot_approvals_total", "Approvals", ["action"])
REQ_LAT = Histogram("copilot_request_seconds_bucket", "Request latency", ["path","method","status"])
