
import json, os, sys
from fastapi.testclient import TestClient

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "services", "cluster-maintenance-concierge")))

from app.main import app

def test_blocker_warning_preview():
    client = TestClient(app)
    payload = {
        "desiredControlPlaneVersion": None,
        "desiredNodeVersion": None,
        "timePerNodeMinutes": 8,
        "respectMaintenanceWindows": False,
        "perPoolOverrides": {}
    }
    r = client.post("/preview", json=payload)
    assert r.status_code == 200
    data = r.json()
    risks = data.get("risks", [])
    levels = {x["level"] for x in risks}
    assert "BLOCKER" in levels, "Expected a BLOCKER risk for single-replica + PDB mock"
