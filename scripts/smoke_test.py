"""Local API smoke test. Run while uvicorn is serving on 127.0.0.1:18080."""

import json
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:18080"
DOCS = Path(__file__).resolve().parent.parent / "docs"

with httpx.Client(timeout=30) as client:
    health = client.get(f"{BASE}/healthz").json()
    cfg = client.get(f"{BASE}/api/config").json()
    with (DOCS / "demo_frame_a.png").open("rb") as f:
        detect = client.post(f"{BASE}/api/detect", files={"file": ("a.png", f, "image/png")}).json()
    with (DOCS / "demo_frame_a.png").open("rb") as a, (DOCS / "demo_frame_b.png").open("rb") as b:
        compare = client.post(
            f"{BASE}/api/compare",
            files={"frame_a": ("a.png", a, "image/png"), "frame_b": ("b.png", b, "image/png")},
            data={"gap_seconds": "600", "shift_px": "18"},
        ).json()
    auth = client.post(f"{BASE}/api/auth/verify", json={"accessToken": "dummy"}).json()

print(
    json.dumps(
        {
            "health": health,
            "config": cfg,
            "detect_count": detect.get("count"),
            "detect_mode": detect.get("mode"),
            "compare_static": len(compare.get("static_candidates", [])),
            "auth": auth,
        },
        indent=2,
    )
)
