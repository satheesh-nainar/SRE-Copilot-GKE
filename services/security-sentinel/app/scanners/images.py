import os, json, asyncio, shlex
from typing import Dict, Any

class ImageScanner:
    def __init__(self):
        self.trivy = os.environ.get("TRIVY_BIN", "trivy")
        self.trivy_server = os.environ.get("TRIVY_SERVER_URL")

    async def scan_image(self, image: str) -> Dict[str, Any]:
        # Prefer server mode if provided
        if self.trivy_server:
            cmd = f"{self.trivy} client --remote {shlex.quote(self.trivy_server)} --format json --quiet {shlex.quote(image)}"
        else:
            cmd = f"{self.trivy} image --format json --quiet {shlex.quote(image)}"
        try:
            proc = await asyncio.create_subprocess_shell(cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            stdout, stderr = await proc.communicate()
            if proc.returncode != 0:
                return {"error": f"trivy exit {proc.returncode}", "stderr": stderr.decode()}
            return json.loads(stdout.decode() or "{}")
        except Exception as e:
            # Trivy not present; return stub
            return {"warning": f"Trivy unavailable: {e}", "Results": []}

    def summarize(self, report: Dict[str, Any]) -> Dict[str, int]:
        sev = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "UNKNOWN": 0}
        results = report.get("Results", [])
        for r in results:
            for v in r.get("Vulnerabilities", []) or []:
                s = v.get("Severity", "UNKNOWN").upper()
                sev[s] = sev.get(s, 0) + 1
        return sev
