"""Call the official SoloHost validator for this package."""

import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = os.getenv("SOLOHOST_API", "https://solohost-nohcqud24xwnsmna.staging.piappengine.com") + "/api/apps/validate"

payload = json.dumps(
    {
        "composeYaml": (ROOT / "docker-compose.yml").read_text(encoding="utf-8"),
        "configOptionsYaml": (ROOT / "config_options.yml").read_text(encoding="utf-8"),
    }
).encode("utf-8")

req = urllib.request.Request(URL, data=payload, headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=60) as resp:
        result = json.loads(resp.read().decode("utf-8"))
except Exception as exc:
    print(f"UNREACHABLE: {type(exc).__name__}: {exc}")
    sys.exit(3)

print(json.dumps(result, ensure_ascii=False, indent=2))
sys.exit(0 if result.get("ok") else 1)
