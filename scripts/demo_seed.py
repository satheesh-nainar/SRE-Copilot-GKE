import requests, sys, json
BASE = sys.argv[1] if len(sys.argv)>1 else "http://localhost:8080"
samples = [
  {"kind":"api-change","title":"Backward-incompatible change in cartservice /AddItem","details":{"risk":"BREAKING_MAJOR","recommendation":"Introduce /v2 and canary"}},
  {"kind":"perf","title":"CPU throttling on recommendationservice","details":{"suggest":"Raise requests to 200m, add HPA 2→6 target 75%"}},
  {"kind":"security","title":"Public LoadBalancer on adservice:9555","details":{"suggest":"Switch to ClusterIP + Ingress allowlist"}},
  {"kind":"maintenance","title":"Node pool upgrade available (1.31→1.32)","details":{"plan":"Surge upgrade maxSurge=1 maxUnavailable=0"}}
]
for f in samples:
  r = requests.post(f"{BASE}/api/findings", json=f, timeout=10)
  print(r.status_code, r.text)
