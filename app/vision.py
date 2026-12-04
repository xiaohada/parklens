"""Detection and two-frame static-candidate logic for ParkLens."""

from __future__ import annotations

import hashlib
import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "nonmotor_yolov8m_best.onnx"
ONNX_SIZE = 1280
ONNX_PAD = 114

_model = None
_model_kind = ""
_model_error = ""


def load_model(path: str | None = None) -> tuple[bool, str]:
    """Load ONNX Runtime first, then torch YOLO. Returns (loaded, error)."""
    global _model, _model_kind, _model_error
    if _model is not None:
        return True, ""
    target = Path(path) if path else MODEL_PATH
    if not target.exists():
        _model_error = f"model not found: {target}"
        return False, _model_error
    try:
        if target.suffix.lower() == ".onnx":
            import onnxruntime as ort

            _model = ort.InferenceSession(str(target), providers=["CPUExecutionProvider"])
            _model_kind = "onnx"
        else:
            from ultralytics import YOLO

            _model = YOLO(str(target))
            _model_kind = "yolo"
        return True, ""
    except Exception as exc:  # dependency or runtime failure, surfaced to /healthz
        _model_error = f"{type(exc).__name__}: {exc}"
        return False, _model_error


def iou(a: dict[str, Any], b: dict[str, Any]) -> float:
    ix1, iy1 = max(a["x1"], b["x1"]), max(a["y1"], b["y1"])
    ix2, iy2 = min(a["x2"], b["x2"]), min(a["y2"], b["y2"])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    area_a = max(0.0, a["x2"] - a["x1"]) * max(0.0, a["y2"] - a["y1"])
    area_b = max(0.0, b["x2"] - b["x1"]) * max(0.0, b["y2"] - b["y1"])
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def center_shift(a: dict[str, Any], b: dict[str, Any]) -> float:
    ax = (a["x1"] + a["x2"]) / 2
    ay = (a["y1"] + a["y2"]) / 2
    bx = (b["x1"] + b["x2"]) / 2
    by = (b["y1"] + b["y2"]) / 2
    return math.hypot(ax - bx, ay - by)


def _dark_blobs(img: Image.Image, conf: float) -> list[dict[str, Any]]:
    """Deterministic connected-component scan on dark pixels: demo only, not a trained detector."""
    scale_w = 240
    scale_h = max(1, round(img.height * scale_w / img.width))
    small = img.convert("RGB").resize((scale_w, scale_h))
    px = small.load()
    dark = {
        (x, y)
        for y in range(scale_h)
        for x in range(scale_w)
        if 0.299 * px[x, y][0] + 0.587 * px[x, y][1] + 0.114 * px[x, y][2] < 58
    }
    seen: set[tuple[int, int]] = set()
    out: list[dict[str, Any]] = []
    sx, sy = img.width / scale_w, img.height / scale_h
    for seed in sorted(dark):
        if seed in seen:
            continue
        stack = [seed]
        seen.add(seed)
        xs, ys = [], []
        while stack:
            x, y = stack.pop()
            xs.append(x)
            ys.append(y)
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) in dark and (nx, ny) not in seen:
                    seen.add((nx, ny))
                    stack.append((nx, ny))
        area = len(xs)
        if area < 18 or area > 2200:
            continue
        x1, x2, y1, y2 = min(xs), max(xs), min(ys), max(ys)
        fill = area / max(1, (x2 - x1 + 1) * (y2 - y1 + 1))
        score = min(0.99, 0.45 + fill * 0.35 + min(area / 400.0, 1.0) * 0.2)
        if score < conf:
            continue
        out.append(
            {
                "x1": round(x1 * sx, 1),
                "y1": round(y1 * sy, 1),
                "x2": round((x2 + 1) * sx, 1),
                "y2": round((y2 + 1) * sy, 1),
                "conf": round(score, 3),
                "label": "synthetic-object",
            }
        )
    return sorted(out, key=lambda d: (-d["conf"], d["x1"], d["y1"]))[:40]


def synthetic_detections(img: Image.Image, conf: float = 0.25) -> list[dict[str, Any]]:
    return _dark_blobs(img, conf)


def _onnx_detections(image: Image.Image, conf: float, session: Any) -> list[dict[str, Any]]:
    """Decode YOLOv8 ONNX output [1,5,33600] with letterbox reversal and NMS."""
    import numpy as np

    r = min(ONNX_SIZE / image.width, ONNX_SIZE / image.height)
    nw, nh = round(image.width * r), round(image.height * r)
    pad_x, pad_y = (ONNX_SIZE - nw) / 2, (ONNX_SIZE - nh) / 2
    canvas = Image.new("RGB", (ONNX_SIZE, ONNX_SIZE), (ONNX_PAD,) * 3)
    canvas.paste(image.resize((nw, nh), Image.BILINEAR), (int(pad_x), int(pad_y)))
    tensor = np.asarray(canvas, dtype=np.float32).transpose(2, 0, 1)[None] / 255.0
    raw = session.run(None, {session.get_inputs()[0].name: tensor})[0][0]
    cx, cy, bw, bh, scores = raw
    keep = np.where(scores >= conf)[0]
    if not len(keep):
        return []
    boxes = np.stack(
        [
            (cx - bw / 2 - pad_x) / r,
            (cy - bh / 2 - pad_y) / r,
            (cx + bw / 2 - pad_x) / r,
            (cy + bh / 2 - pad_y) / r,
        ],
        axis=1,
    )[keep]
    scores = scores[keep]
    order = np.argsort(-scores)
    boxes, scores = boxes[order], scores[order]

    out: list[dict[str, Any]] = []
    while len(boxes):
        first = boxes[0]
        out.append(
            {
                "x1": round(float(max(0.0, first[0])), 1),
                "y1": round(float(max(0.0, first[1])), 1),
                "x2": round(float(min(image.width, first[2])), 1),
                "y2": round(float(min(image.height, first[3])), 1),
                "conf": round(float(scores[0]), 4),
                "label": "non-motor",
            }
        )
        if len(out) >= 40:
            break
        xx1 = np.maximum(first[0], boxes[:, 0])
        yy1 = np.maximum(first[1], boxes[:, 1])
        xx2 = np.minimum(first[2], boxes[:, 2])
        yy2 = np.minimum(first[3], boxes[:, 3])
        inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
        area = np.maximum(0.0, boxes[:, 2] - boxes[:, 0]) * np.maximum(0.0, boxes[:, 3] - boxes[:, 1])
        first_area = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
        iou = inter / np.maximum(area + first_area - inter, 1e-6)
        keep_mask = iou <= 0.7
        boxes, scores = boxes[keep_mask], scores[keep_mask]
    return out


def detect(image: Image.Image, conf: float, model_path: str | None = None) -> tuple[list[dict[str, Any]], str]:
    loaded, _ = load_model(model_path)
    if not loaded:
        return synthetic_detections(image, conf), "demo-synthetic"
    assert _model is not None
    if _model_kind == "onnx":
        return _onnx_detections(image, conf, _model), "yolo"
    result = _model(image, conf=conf, iou=0.7, imgsz=1280)[0]
    boxes: list[dict[str, Any]] = []
    names = getattr(result, "names", {}) or {}
    for box in result.boxes:
        xyxy = box.xyxy[0].tolist()
        boxes.append(
            {
                "x1": float(xyxy[0]),
                "y1": float(xyxy[1]),
                "x2": float(xyxy[2]),
                "y2": float(xyxy[3]),
                "conf": round(float(box.conf[0].item()), 4),
                "label": str(names.get(int(box.cls[0].item()), int(box.cls[0].item()))),
            }
        )
    return boxes, "yolo"


def static_candidates(
    a: list[dict[str, Any]], b: list[dict[str, Any]], shift_px: float, min_iou: float = 0.25
) -> list[dict[str, Any]]:
    """Match detections across two frames and flag low-motion pairs."""
    used: set[int] = set()
    out: list[dict[str, Any]] = []
    for i, first in enumerate(a):
        best_j, best_dist, best_iou = -1, float("inf"), 0.0
        for j, second in enumerate(b):
            if j in used or first["label"] != second["label"]:
                continue
            d = center_shift(first, second)
            overlap = iou(first, second)
            if overlap < min_iou:
                continue
            if d < best_dist:
                best_j, best_dist, best_iou = j, d, overlap
        if best_j >= 0 and best_dist <= shift_px:
            used.add(best_j)
            out.append(
                {
                    "label": first["label"],
                    "frame_a": first,
                    "frame_b": b[best_j],
                    "shift_px": round(best_dist, 2),
                    "iou": round(best_iou, 3),
                    "verdict": "static-candidate",
                }
            )
    return out


def annotate(image: Image.Image, boxes: list[dict[str, Any]], color: str = "#e8b94a") -> Image.Image:
    out = image.convert("RGB").copy()
    draw = ImageDraw.Draw(out)
    for box in boxes:
        xy = (box["x1"], box["y1"], box["x2"], box["y2"])
        draw.rectangle(xy, outline=color, width=2)
        draw.text((box["x1"] + 3, box["y1"] + 3), f"{box['label']} {box['conf']:.2f}", fill=color)
    return out


def fingerprint(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()[:16]
