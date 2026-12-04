# Pi Next submission checklist

Deadline: 2027-01-05 23:59 PST (2027-01-06 07:59 UTC, 2027-01-06 15:59 Beijing). Source: minepi.com/pi-next, fetched 2026-12-04.

| Requirement | Status | File / action |
| --- | --- | --- |
| English app name | Ready | `ParkLens` |
| Logo | Ready | `docs/logo.png` |
| English description | Ready | README first paragraph |
| Preview images | Ready | `docs/demo_preview.png`, `docs/demo_frame_a.png` |
| Demo video <= 3 min | Ready (synthetic data) | `docs/demo_ui.mp4` (18 s, real UI walkthrough; frames are synthetic, badge shows `demo-synthetic`). `docs/demo.mp4` is the older 6 s clip. |
| Privacy policy | Ready (local) | `PRIVACY.md`; public HTML + demo page staged in `site/index.html`, awaiting publish consent |
| PiNet | Portal step | Register `<subdomain>.pinet.com` in Developer Portal after Ecosystem App listing |
| Pi sign-in | Code ready | `/api/auth/verify`, needs `PI_API_KEY` and Developer Portal app registration |
| Pi payments | Code ready | `/api/payments/approve`, `/api/payments/complete`, needs `PI_API_KEY` |
| SoloHost package | Validated | `docker-compose.yml`, `config_options.yml` — official validator returned `ok:true` from x99 on 2026-12-04; local network still gets proxy 502 |
| Public Docker image | Built, not pushed | ONNX image `ghcr.io/xiaohada/parklens:1.0.0` built on x99 (668MB), container health `ok`, `/api/config` mode `yolo`. Push needs GitHub PAT with `packages:write` or another public registry |
| Register in Developer Console | User action | All team members must register under Hackathon tab |
| Final submit | User action | One member submits app + video link + team list + SoloHost App ID |

Demo videos and preview images are labelled synthetic. Nothing in `docs/` is real aerial footage.
