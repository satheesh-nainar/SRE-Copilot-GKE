
import os, yaml

def load_ops_config(path: str) -> dict:
    if not os.path.exists(path):
        # default: India Standard Time (Asia/Kolkata) weekend early morning
        return {
            "timezone": "Asia/Kolkata",
            "maintenance_windows": [
                {"day_of_week": 6, "start": "02:00", "end": "06:00"},  # Sunday
                {"day_of_week": 0, "start": "02:00", "end": "06:00"},  # Monday
            ]
        }
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}
