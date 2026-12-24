import json
import os
from datetime import datetime, timezone
from pathlib import Path

LOGS_DIR = Path(os.environ.get("LOGS_DIR") or Path(__file__).resolve().parents[2] / "logs")


def write_log(name: str, entry: dict):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    with open(LOGS_DIR / name, "a", encoding="utf-8") as file:
        file.write(json.dumps({"at": now, **entry}, ensure_ascii=False) + "\n")
