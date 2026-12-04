"""Generate synthetic aerial frames, results and video frames. No numpy required."""

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.vision import annotate, detect, static_candidates  # noqa: E402
DOCS = ROOT / "docs"
FRAMES = DOCS / "frames"
DOCS.mkdir(exist_ok=True)
FRAMES.mkdir(exist_ok=True)

W, H = 960, 540
random.seed(7)


def make_frame(index: int, moving: bool) -> Image.Image:
    img = Image.new("RGB", (W, H), (111, 122, 101))
    d = ImageDraw.Draw(img)
    for y in range(0, H, 54):
        d.line((0, y, W, y), fill=(96, 106, 88), width=2)
    for x in range(0, W, 64):
        d.line((x, 0, x, H), fill=(96, 106, 88), width=2)
    d.rectangle((60, 60, 900, 480), outline=(73, 81, 68), width=4)
    scooter_color = (28, 32, 36)
    for i in range(6):
        bx = 130 + i * 130
        by = 150 + (i % 2) * 120
        if moving and i == 3:
            bx += index * 60
        d.rounded_rectangle((bx, by, bx + 46, by + 78), radius=10, fill=scooter_color)
        d.ellipse((bx + 8, by + 66, bx + 22, by + 80), fill=(15, 17, 19))
        d.ellipse((bx + 30, by + 66, bx + 44, by + 80), fill=(15, 17, 19))
    d.text((20, 18), "SYNTHETIC DEMO - not real aerial footage", fill=(232, 185, 74))
    return img


a = make_frame(0, moving=False)
b = make_frame(1, moving=True)
a.save(DOCS / "demo_frame_a.png")
b.save(DOCS / "demo_frame_b.png")

boxes_a, mode_a = detect(a, 0.25, "does-not-exist.pt")
boxes_b, mode_b = detect(b, 0.25, "does-not-exist.pt")
found = static_candidates(boxes_a, boxes_b, shift_px=18)
result = {
    "mode": mode_a,
    "synthetic": True,
    "gap_seconds": 600,
    "shift_px": 18,
    "count_a": len(boxes_a),
    "count_b": len(boxes_b),
    "static_candidates": len(found),
    "boxes": boxes_a,
}
(DOCS / "demo_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

annotate(a, boxes_a).save(DOCS / "demo_annotated.png")

preview = Image.new("RGB", (W * 2, H), (14, 17, 22))
preview.paste(annotate(a, boxes_a), (0, 0))
preview.paste(annotate(b, boxes_b), (W, 0))
preview.save(DOCS / "demo_preview.png")

for i in range(60):
    frame = make_frame(i // 10, moving=True)
    frame.save(FRAMES / f"frame_{i:03d}.png")

logo = Image.new("RGB", (512, 512), (14, 17, 22))
ld = ImageDraw.Draw(logo)
ld.rectangle((24, 24, 488, 488), outline=(232, 185, 74), width=6)
ld.rectangle((96, 150, 264, 330), outline=(232, 185, 74), width=12)
ld.rectangle((288, 150, 416, 330), outline=(215, 221, 229), width=12)
ld.line((96, 380, 416, 380), fill=(124, 139, 156), width=8)
logo.save(DOCS / "logo.png")

print(json.dumps(result, ensure_ascii=False))
