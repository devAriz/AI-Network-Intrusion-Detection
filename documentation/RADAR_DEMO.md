# Attack Radar & "Sneak Past the AI" Classroom Demo Guide

This guide covers running the Attack Radar replay and the optional "Sneak Past the AI" classroom game on your own laptop.

> **Scope reminder:** The Attack Radar model detects **recorded CIC-IDS2017 port scans only** (Friday 7 July 2017 capture, fixed threshold `>= 0.25`). It is not a live network monitor and does not detect DDoS or other attack types.

---

## 1. Normal Mode (Loopback Only — Default)

Run from the project root in Windows PowerShell:

```powershell
.\.venv312\Scripts\python.exe serve_dashboard.py
```

- Serves the dashboard, Attack Radar, and game locally at **`http://127.0.0.1:8765/`**.
- No LAN port is opened. Only this computer can reach the server.

---

## 2. Classroom Mode (Optional LAN Game Server — OFF by Default)

To let classmates submit flows from their phones during a live presentation, pass `--classroom` explicitly:

```powershell
.\.venv312\Scripts\python.exe serve_dashboard.py --classroom
```

Optional flags:
- `--classroom-port 8766` — change the LAN game port (default `8766`).
- `--classroom-host <LAN-IP>` — override the printed IP for the QR code if the laptop has multiple network adapters.

### Security Boundaries in Classroom Mode
- **Main dashboard (`http://127.0.0.1:8765/`):** Stays strictly loopback-only with the original `Host` and `Origin` checks. CSV uploads (`/api/predict`), saved examples (`/api/examples`), Attack Radar controls (`/api/radar/*`), and leaderboard reset (`/api/game/reset`) are **never** exposed on the LAN.
- **Classroom LAN server (`http://<LAN-IP>:8766/play`):** Exposes **only** the phone join page (`/play` + built `/assets/*`) and three read/submit game endpoints (`/api/game/info`, `/api/game/leaderboard`, `/api/game/submit`).
- **Abuse controls:** Small JSON payloads only (`<= 2048 bytes`, `Content-Type: application/json`, no file uploads), strict integer/enum validation, nickname length (2–20 chars) and profanity filter, and per-device sliding-window rate limiting (5 submissions per 30 seconds, HTTP `429`).

### University Wi-Fi Warning & Phone Hotspot Fallback
Many university Wi-Fi networks enable **AP / client isolation**, which blocks direct device-to-device traffic between a student's phone and the presenter's laptop even when both are on the same SSID.

- **If phones cannot open `http://<LAN-IP>:8766/play`:** Turn on a **personal phone hotspot**, connect the presenter's laptop and classmates' phones to that hotspot, and restart `serve_dashboard.py --classroom` so it picks up the hotspot LAN IP.
- **Windows Firewall prompt:** On first launch with `--classroom`, Windows Defender Firewall may ask to allow Python on Private networks so phones can reach port `8766`.
