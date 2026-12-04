# ParkLens

Local aerial non-motor vehicle detection and two-frame static-candidate review for Pi SoloHost. Upload two frames of the same area; the app returns boxes and flags objects whose centre moved less than a threshold. All frames stay on the node that runs the app.

## Quick start

```bash
python -m uvicorn app.main:app --app-dir . --host 127.0.0.1 --port 18080
python scripts/make_demo.py
python scripts/smoke_test.py
python -m unittest discover -s tests -t . -v
```

Open `http://127.0.0.1:18080`. Inference uses `models/nonmotor_yolov8m_best.onnx` via ONNX Runtime. The dashboard shows `demo-synthetic` only when that file is missing; the `.pt` weights are kept for export and are not loaded at runtime.

## Measured numbers

Training log `D:\workspace2026\nonmotor_yolov8m\results.csv` (model trained 2026-10-12, before this hackathon):

- Best `mAP50`: 0.8515 at epoch 154.
- Epoch 200: `mAP50` 0.84489, `mAP50-95` 0.67219, precision 0.79328, recall 0.79592.

Local smoke test on 2026-12-04 (5 unit tests, 1 API smoke run): health `ok`, 6 synthetic boxes on the demo frame, 5 static candidates out of 6 objects when one object moved 60 px, local auth returns `mode: local`. These are demo-mode numbers, not end-to-end YOLO accuracy.

Real-model checks on 2026-12-04:

- `nonmotor_yolov8m_best.pt` loads and infers successfully (7.4 s cold load, ~0.5 s per frame).
- Exported ONNX (`opset=17`, 99.3 MB) decodes to the same 17 boxes as Ultralytics ONNX Runtime on the synthetic demo frame at `conf=0.0001`, with coordinate differences under 1 px. At the default `conf=0.25` that frame returns 0 boxes, as expected.
- The built Docker image starts in `yolo` mode: `/healthz` returns `ok`, `/api/config` returns `mode: yolo`.
- No real aerial frame was available locally, so end-to-end detection accuracy remains untested. The 18 s UI walkthrough is `docs/demo_ui.mp4`.

## Docker image

```bash
docker build -t ghcr.io/xiaohada/parklens:1.0.0 .
docker push ghcr.io/xiaohada/parklens:1.0.0
```

The image uses ONNX Runtime only (no torch/CUDA), is 668 MB, and was built and started successfully on x99 on 2026-12-04. It must be pushed to a public registry before SoloHost can install it; `docker-compose.yml` pins `1.0.0`.

## SoloHost publish

Open SoloHost → new app → paste `docker-compose.yml` and `config_options.yml` into their fields → submit. There is no zip or folder upload. Validate first:

```bash
python scripts/validate_package.py
```

`PI_API_KEY` is optional at install. With Pi sign-in off the app runs in local mode and can be browsed through PiNet without Pi authentication; with it on, `/api/auth/verify` checks the access token against `https://api.minepi.com/v2/me`. Payments use the server-side U2A approve/complete calls from the official Pi demo app.

## PiNet

PiNet is registered in the Pi Developer Portal, not in code: the app must be listed in the Ecosystem App Directory, then register a subdomain under the verified app domain (`<subdomain>.pinet.com` with a numeric suffix). The local-mode dashboard does not block on `Pi.authenticate`, so PiNet visitors can view detection results before signing in. Sign-in and payments still require the Pi Browser.

## Limits

- The model detects non-motor vehicles. It does not decide whether parking is legal.
- Static candidate needs two frames from the same crop, altitude and heading. Camera drift produces false positives.
- Demo mode uses deterministic dark-blob connected components on synthetic frames. It is not the trained model.
- Local Windows Python has a broken `numpy` install. Tests on 2026-12-04 used an isolated `numpy==2.4.6` copy; the Docker image installs its own dependencies fresh.
- The ONNX decoder assumes a single-class YOLOv8 output of shape `(1, 5, 33600)`. Re-exporting with a different class count or end-to-end NMS requires updating `_onnx_detections`.
- The hosted SoloHost validator returned `ok:true` for `docker-compose.yml` + `config_options.yml` when called from x99 on 2026-12-04. The local Windows network still gets a proxy 502, so `scripts/validate_package.py` fails there even though the package is valid.
- No Pi Ads, no subscription contracts, no on-chain storage yet.

## Pre-existing work disclosure

The YOLOv8m weights and their training log predate the hackathon (2026-10-12). New work for this hackathon: FastAPI service, two-frame static-candidate logic, ONNX export and runtime decoder, SoloHost package, Pi auth/payment endpoints, demo generator and tests.
