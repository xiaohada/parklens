"""ParkLens API: aerial non-motor vehicle detection and static-candidate review."""

from __future__ import annotations

import io
import os
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

import httpx
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from . import vision

BASE = Path(__file__).resolve().parent
DATA = BASE.parent / "data"
DATA.mkdir(exist_ok=True)
DB = DATA / "orders.db"

APP_TITLE = os.getenv("APP_TITLE", "ParkLens")
PI_API_URL = os.getenv("PLATFORM_API_URL", "https://api.minepi.com")
PI_API_KEY = os.getenv("PI_API_KEY", "")
PI_AUTH_ENABLED = os.getenv("PI_AUTH_ENABLED", "false").lower() == "true"
MODEL_CONF = float(os.getenv("MODEL_CONF", "0.25"))
STATIC_SHIFT_PX = float(os.getenv("STATIC_SHIFT_PX", "18"))
MODEL_PATH = os.getenv("MODEL_PATH", "")

app = FastAPI(title=APP_TITLE, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


def init_db() -> None:
    with sqlite3.connect(DB) as con:
        con.execute(
            """CREATE TABLE IF NOT EXISTS orders (
                payment_id TEXT PRIMARY KEY,
                user_uid TEXT,
                amount REAL,
                memo TEXT,
                txid TEXT,
                paid INTEGER DEFAULT 0,
                cancelled INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )


init_db()


@app.get("/")
def index() -> FileResponse:
    return FileResponse(BASE / "static" / "index.html")


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    return {
        "ok": True,
        "app": APP_TITLE,
        "version": "1.0.0",
        "pi_auth_enabled": PI_AUTH_ENABLED,
        "pi_api_key_present": bool(PI_API_KEY),
    }


@app.get("/api/config")
def config() -> dict[str, Any]:
    loaded, err = vision.load_model(MODEL_PATH or None)
    return {
        "mode": "yolo" if loaded else "demo-synthetic",
        "model_error": "" if loaded else err,
        "model_conf": MODEL_CONF,
        "static_shift_px": STATIC_SHIFT_PX,
        "pi_auth_enabled": PI_AUTH_ENABLED,
        "synthetic": not loaded,
    }


def _read_image(data: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"invalid image: {exc}") from exc


@app.post("/api/detect")
async def detect(file: UploadFile = File(...), conf: float = MODEL_CONF) -> dict[str, Any]:
    data = await file.read()
    boxes, mode = vision.detect(_read_image(data), conf, MODEL_PATH or None)
    return {
        "filename": file.filename,
        "mode": mode,
        "synthetic": mode == "demo-synthetic",
        "sha256_16": vision.fingerprint(data),
        "count": len(boxes),
        "boxes": boxes,
    }


@app.post("/api/compare")
async def compare(
    frame_a: UploadFile = File(...),
    frame_b: UploadFile = File(...),
    gap_seconds: float = 600,
    shift_px: float = STATIC_SHIFT_PX,
) -> dict[str, Any]:
    a_data, b_data = await frame_a.read(), await frame_b.read()
    boxes_a, mode_a = vision.detect(_read_image(a_data), MODEL_CONF, MODEL_PATH or None)
    boxes_b, mode_b = vision.detect(_read_image(b_data), MODEL_CONF, MODEL_PATH or None)
    candidates = vision.static_candidates(boxes_a, boxes_b, shift_px)
    return {
        "mode": mode_a if mode_a == mode_b else "mixed",
        "synthetic": mode_a == "demo-synthetic" or mode_b == "demo-synthetic",
        "gap_seconds": gap_seconds,
        "shift_px": shift_px,
        "count_a": len(boxes_a),
        "count_b": len(boxes_b),
        "static_candidates": candidates,
        "note": "Static candidate only. Not a legal parking-violation determination.",
    }


@app.post("/api/auth/verify")
async def auth_verify(payload: dict[str, Any]) -> dict[str, Any]:
    token = payload.get("accessToken", "")
    if not token:
        raise HTTPException(status_code=400, detail="accessToken required")
    if not PI_AUTH_ENABLED:
        return {"ok": True, "mode": "local", "user": {"uid": "local", "username": "local"}}
    if not PI_API_KEY:
        return JSONResponse(  # type: ignore[return-value]
            status_code=503,
            content={"ok": False, "error": "PI_API_KEY not configured"},
        )
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await client.get(
            f"{PI_API_URL}/v2/me", headers={"Authorization": f"Bearer {token}"}
        )
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="invalid Pi access token")
    me = resp.json()
    return {"ok": True, "mode": "pi", "user": me}


def _platform_headers() -> dict[str, str]:
    if not PI_API_KEY:
        raise HTTPException(status_code=503, detail="PI_API_KEY not configured")
    return {"Authorization": f"Key {PI_API_KEY}"}


@app.post("/api/payments/approve")
async def payment_approve(payload: dict[str, Any]) -> dict[str, Any]:
    payment_id = str(payload.get("paymentId", ""))
    if not payment_id:
        raise HTTPException(status_code=400, detail="paymentId required")
    headers = _platform_headers()
    async with httpx.AsyncClient(timeout=20) as client:
        detail = await client.get(f"{PI_API_URL}/v2/payments/{payment_id}", headers=headers)
        if detail.status_code != 200:
            raise HTTPException(status_code=502, detail="Pi payment lookup failed")
        info = detail.json()
        result = await client.post(f"{PI_API_URL}/v2/payments/{payment_id}/approve", headers=headers)
    if result.status_code not in (200, 201):
        raise HTTPException(status_code=502, detail="Pi payment approve failed")
    with sqlite3.connect(DB) as con:
        con.execute(
            "INSERT OR REPLACE INTO orders(payment_id,user_uid,amount,memo) VALUES(?,?,?,?)",
            (
                payment_id,
                str(payload.get("userUid", "")),
                float(info.get("amount", 0) or 0),
                str(info.get("metadata", {}).get("memo", "")),
            ),
        )
    return {"ok": True, "paymentId": payment_id, "approved": True}


@app.post("/api/payments/complete")
async def payment_complete(payload: dict[str, Any]) -> dict[str, Any]:
    payment_id = str(payload.get("paymentId", ""))
    txid = str(payload.get("txid", ""))
    if not payment_id or not txid:
        raise HTTPException(status_code=400, detail="paymentId and txid required")
    async with httpx.AsyncClient(timeout=20) as client:
        result = await client.post(
            f"{PI_API_URL}/v2/payments/{payment_id}/complete",
            headers=_platform_headers(),
            json={"txid": txid},
        )
    if result.status_code not in (200, 201):
        raise HTTPException(status_code=502, detail="Pi payment complete failed")
    with sqlite3.connect(DB) as con:
        con.execute("UPDATE orders SET paid=1,txid=? WHERE payment_id=?", (txid, payment_id))
    return {"ok": True, "paymentId": payment_id, "paid": True}


@app.get("/api/orders")
def orders() -> list[dict[str, Any]]:
    with sqlite3.connect(DB) as con:
        rows = con.execute(
            "SELECT payment_id,amount,memo,txid,paid,cancelled,created_at FROM orders ORDER BY created_at DESC LIMIT 50"
        ).fetchall()
    return [
        {
            "payment_id": r[0],
            "amount": r[1],
            "memo": r[2],
            "txid": r[3],
            "paid": bool(r[4]),
            "cancelled": bool(r[5]),
            "created_at": r[6],
        }
        for r in rows
    ]
