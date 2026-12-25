r"""Run the React dashboard together with its local prediction API.

How to run (from the project folder):
    .\.venv312\Scripts\python.exe serve_dashboard.py

It builds the web page first if the frontend has changed (this needs Node.js), then
serves the page and the API at http://127.0.0.1:8765 and opens it in your browser.
Stop it with Ctrl+C.

The API, used by the Analyze CSV and Alerts pages (answers are JSON unless noted):
    GET  /api/health
    GET  /api/examples           the example files the page offers
    GET  /api/examples/<id>      one example file (text/csv)
    POST /api/predict?model=<id>
         body: the CSV file itself, sent with Content-Type: text/csv
         answer: {"ok": true, predictions, counts, csv, alerts_csv, ...} or, for a file
         predict_csv.py rejects, {"ok": false, "error": "<predict_csv.py's message>"}
    POST /api/explain?model=dt_3
         body: a CSV with exactly one data row, checked the same way
         answer: {"ok": true, steps, label, training_counts, training_total}, the row's real
         path through the default decision tree (see explain_tree.py)

Every check and prediction is done by predict_csv.py, the same code as the command line,
so the page and the command line give the same answers and error messages.
Uploaded files are handled in memory and never written to disk. The server only listens
on 127.0.0.1, so no other computer can reach it.

Attack Radar (recorded port-scan replay, see radar_live.py):
    GET  /api/radar/info          replay size, frozen threshold and the saved Friday result
    GET  /api/radar/state?after=N the replay state plus every judged flow numbered N or later
    POST /api/radar/control       JSON {"action": "start"|"pause"|"reset"|"speed", "speed": 1|2|5}

"Sneak Past the AI" classroom game (see radar_game.py):
    GET  /api/game/info           friendly input limits, TCP styles, scan rule, classroom URL
    GET  /api/game/leaderboard    ranked evasions, counts, and recent attempts
    POST /api/game/submit         JSON flow settings -> frozen model score & verdict
    POST /api/game/reset          reset leaderboard (loopback 127.0.0.1 ONLY, never on LAN)

Live Monitor (see live_detector.py, which runs in its own window):
    GET  /api/live/status         the detector's latest status file. This server only reads
                                  that file. It never captures network traffic itself.

Optional classroom mode (OFF by default):
    .\.venv312\Scripts\python.exe serve_dashboard.py --classroom
Starts a second, restricted LAN server (default port 8766) exposing ONLY the phone join
page (/play) and game API (/api/game/info, /api/game/leaderboard, /api/game/submit) with
per-device rate limiting and no file uploads. Every other route stays on 127.0.0.1:8765.
Note: some university Wi-Fi networks block device-to-device traffic (client isolation);
if phones cannot reach the laptop, use a phone hotspot as fallback.
"""

import argparse
import csv
import functools
import io
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
import socket
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

import explain_tree
import live_records
import predict_csv
import radar_game
import radar_live
from model_catalog import EXAMPLES, MODELS, UPGRADED_EXAMPLES, UPGRADED_MODELS

PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
FRONTEND_FOLDER = os.path.join(PROJECT_FOLDER, "frontend")
BUILD_FOLDER = os.path.join(FRONTEND_FOLDER, "dist")
LIVE_MODEL = os.path.join(PROJECT_FOLDER, "artifacts", "live_v1", "model.joblib")
HOST = "127.0.0.1"
PORT = 8765
CLASSROOM_PORT = 8766
MAX_UPLOAD_BYTES = 20 * 1024 * 1024     # 20 MB: far above the 400-record sample (about 25 kB)
MAX_LINES = 100_000                     # the full 25,195-record held-out set fits four times over
UPLOAD_DEADLINE_SECONDS = 60            # the whole upload must arrive within this time
DRAIN_DEADLINE_SECONDS = 10             # reading and discarding an upload we are refusing as "busy"
MAX_JSON_BYTES = 2048                   # radar and game requests are tiny JSON objects, never files
JSON_DEADLINE_SECONDS = 10              # ... so they must arrive quickly
# At most two files are analyzed at once; a third waits its turn. This keeps memory use
# bounded on a laptop even if the page sends several requests quickly.
ANALYSIS_SLOTS = threading.BoundedSemaphore(2)

# Only pages served from this computer may use the API: this server itself, the Vite
# development server (npm run dev) and the Vite preview server (npm run preview).
LOCAL_PORTS = (PORT, 5173, 4173)
ALLOWED_HOSTS = {f"{name}:{port}" for name in ("127.0.0.1", "localhost") for port in LOCAL_PORTS}
ALLOWED_ORIGINS = {f"http://{host}" for host in ALLOWED_HOSTS}

MODELS_BY_ID = {model["id"]: model for model in MODELS + UPGRADED_MODELS}
EXAMPLES_BY_ID = {example["id"]: example for example in EXAMPLES + UPGRADED_EXAMPLES}
UPGRADED_IDS = {model["id"] for model in UPGRADED_MODELS}
_loaded_models = {}
_model_lock = threading.Lock()
# The one shared Attack Radar replay. It loads the frozen model on first use, so the
# rest of the dashboard starts (and keeps working) even if the radar can't load.
RADAR = radar_live.RadarService()
# Shared "Sneak Past the AI" game session (in-memory leaderboard + per-device rate limiter).
GAME = radar_game.GameSession()
# Set only when --classroom is explicitly enabled; exposed via loopback /api/game/info for QR display.
CLASSROOM_URL = None


def detect_lan_ip():
    """Return this laptop's best local IPv4 address for classroom QR codes (no packets sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))
            address = probe.getsockname()[0]
            if address and not address.startswith("127."):
                return address
    except OSError:
        pass
    try:
        address = socket.gethostbyname(socket.gethostname())
        if address and not address.startswith("127."):
            return address
    except OSError:
        pass
    return HOST


def get_model(model_id):
    """Load a model file once (with predict_csv's own checks) and keep it in memory."""
    with _model_lock:
        if model_id not in _loaded_models:
            path = os.path.join(PROJECT_FOLDER, MODELS_BY_ID[model_id]["model_path"])
            model = predict_csv.load_model(path)
            expected_id = model_id if model_id in UPGRADED_IDS else None
            if model.id != expected_id:
                raise predict_csv.ModelError(f"'{path}' does not contain the expected model '{model_id}'.")
            _loaded_models[model_id] = model
        return _loaded_models[model_id]


def output_csv(header, rows, predictions):
    """The file the CLI would write: the original header plus 'prediction', in the same
    CSV dialect as predict_csv.write_output, built in memory instead of on disk."""
    buffer = io.StringIO(newline="")
    predict_csv.write_predictions(buffer, header, rows, predictions)
    return buffer.getvalue()


def count_lines(data):
    """Physical lines in the file, whatever the line endings (LF, CRLF or a lone CR),
    counting a last line that has no line break at the end."""
    lines = data.count(b"\n") + data.count(b"\r") - data.count(b"\r\n")
    if data and not data.endswith((b"\n", b"\r")):
        lines += 1
    return lines


def header_names(text):
    """The file's column names as the CSV reader sees them (quotes respected), or None."""
    try:
        row = next(csv.reader(io.StringIO(text, newline="")), None)
    except csv.Error:
        return None
    return None if row is None else [name.strip() for name in row]


def decode_checked(data):
    """Count lines before parsing, so a huge file is refused before it takes up memory."""
    if count_lines(data) > MAX_LINES:
        raise predict_csv.InputError(f"the file has more than {MAX_LINES:,} lines, the limit for this page.")
    return predict_csv.decode_upload(data)


def explain(data, model_id):
    """Check a one-row file with predict_csv's rules, then describe its path through the tree."""
    text = decode_checked(data)
    model = get_model(model_id)
    _, rows, values = predict_csv.read_rows(io.StringIO(text, newline=""), model.features, model.categories)
    if len(rows) != 1:
        raise predict_csv.InputError(f"send exactly one data row to explain, not {len(rows):,}.")
    return explain_tree.explain(model, values[0])


def analyze(data, model_id):
    """Check an uploaded file with predict_csv's rules for this model, then predict every row."""
    text = decode_checked(data)
    model = get_model(model_id)
    name = model.name if model_id in UPGRADED_IDS else MODELS_BY_ID[model_id]["name"]
    try:
        header, rows, values = predict_csv.read_rows(io.StringIO(text, newline=""),
                                                     model.features, model.categories)
    except predict_csv.InputError as error:
        error.columns = header_names(text)   # lets the page give an exact hint
        error.model_name = name
        raise
    del text
    predictions = predict_csv.predict(model, values)
    total = len(predictions)
    counts = {label: predictions.count(label) for label in predict_csv.LABELS}
    # The Alerts page's download: only the flagged rows, in the same format as the CLI file.
    alert_rows = [row for row, label in zip(rows, predictions) if label == "Suspicious"]
    # Where each input column is, and a pattern number for each row: rows with the same
    # number gave the model exactly the same inputs, as predict_csv.py read them. The page
    # groups alerts by this number instead of re-implementing predict_csv's reading rules.
    positions = predict_csv.find_feature_columns(header, model.features)
    pattern_of = {}
    patterns = [pattern_of.setdefault(tuple(row_values), len(pattern_of)) for row_values in values]
    # Release the wider numeric tables before building both in-memory downloads.
    del values, pattern_of
    return {
        "model": {"id": model_id, "name": name},
        "header": header,
        "rows": rows,
        "predictions": predictions,
        "inputs": model.features,
        "input_columns": [positions[name] for name in model.features],
        "patterns": patterns,
        "counts": counts,
        # Formatted the way the Overview's saved data is (Python rounding).
        "shares": {label: f"{counts[label] / total:.1%}" for label in predict_csv.LABELS},
        "csv": output_csv(header, rows, predictions),
        "alerts_csv": output_csv(header, alert_rows, ["Suspicious"] * len(alert_rows)),
    }


class LocalServer(ThreadingHTTPServer):
    """The HTTP server, made to refuse a port that another program is already using.

    Python's HTTP server asks for "address reuse". On Linux and macOS that only skips a
    short wait after a restart, but on Windows it lets a second program listen on the
    same port, so a second copy of the dashboard would start silently and the two would
    answer requests in turn. On Windows we ask for exclusive use of the port instead.
    """
    allow_reuse_address = os.name != "nt"
    # Python lets only 5 new connections wait. A browser opens several at once, and when
    # Python was busy some were refused.
    request_queue_size = 64

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class DashboardHandler(SimpleHTTPRequestHandler):
    """Serves the built web page from frontend/dist, plus the /api/ routes."""

    server_version = "NIDS-dashboard"
    sys_version = ""
    timeout = 30   # seconds: a connection that stops sending is dropped instead of waiting forever
    # Windows can report .js files as text/plain, which browsers refuse to run as modules,
    # so the types of the built files are set here instead of read from the system.
    extensions_map = {
        ".html": "text/html; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".svg": "image/svg+xml",
        ".woff2": "font/woff2",
        ".json": "application/json",
        "": "application/octet-stream",
    }

    def list_directory(self, path):
        # Never show folder listings; only the page's own files are served.
        self.send_error(404)
        return None

    def do_HEAD(self):
        if not self.host_allowed():
            return self.send_json(403, {"error": "This server only answers pages on this computer."})
        if self.path_is_odd():
            return self.send_json(404, {"error": "Not found."})
        return super().do_HEAD()

    # -------------------------------------------------------------- safety checks
    def host_allowed(self):
        # Blocks "DNS rebinding": a web page on another site pretending to be 127.0.0.1.
        return self.headers.get("Host", "") in ALLOWED_HOSTS

    def path_is_odd(self):
        # Refuse ".." and backslashes (a folder separator on Windows), even URL-encoded,
        # instead of relying only on the file server to ignore them.
        path = unquote(urlsplit(self.path).path)
        return "\\" in path or ".." in path.split("/")

    def origin_allowed(self):
        origin = self.headers.get("Origin")
        return origin is None or origin in ALLOWED_ORIGINS

    def read_body(self, length, deadline_seconds=None):
        """Read the upload, but give up if all of it hasn't arrived within the deadline,
        even if it keeps trickling in (the socket timeout only catches a silent sender)."""
        if deadline_seconds is None:
            deadline_seconds = UPLOAD_DEADLINE_SECONDS
        deadline = time.monotonic() + deadline_seconds
        data = bytearray()
        try:
            while len(data) < length:
                seconds_left = deadline - time.monotonic()
                if seconds_left <= 0:
                    raise TimeoutError("upload deadline passed")
                # The final read must also finish before the deadline.
                self.connection.settimeout(min(self.timeout, seconds_left))
                chunk = self.rfile.read1(min(length - len(data), 65536))
                if time.monotonic() > deadline:
                    raise TimeoutError("upload deadline passed")
                if not chunk:
                    break
                data.extend(chunk)
        finally:
            self.connection.settimeout(self.timeout)
        return bytes(data)

    def drain_body(self, length):
        """Read and throw away the upload without keeping it. If we reply and close with
        unread data, Windows can reset the connection and the browser never sees our
        answer. Returns False if the upload could not be read in time."""
        deadline = time.monotonic() + DRAIN_DEADLINE_SECONDS
        remaining = length
        try:
            while remaining > 0:
                seconds_left = deadline - time.monotonic()
                if seconds_left <= 0:
                    return False
                self.connection.settimeout(min(self.timeout, seconds_left))
                chunk = self.rfile.read1(min(remaining, 65536))
                if not chunk:
                    return False
                remaining -= len(chunk)
        except OSError:      # includes timeouts and resets
            return False
        finally:
            self.connection.settimeout(self.timeout)
        return True

    def lingering_close(self):
        """Half-close our send side and briefly drain unread request bytes before
        closing the socket. Without this, replying early (such as 408 or 413) while
        upload bytes remain unread in Windows's socket buffer causes Winsock to send
        a TCP reset that aborts the client before it reads our JSON error."""
        self.close_connection = True
        deadline = time.monotonic() + 0.5
        budget = MAX_UPLOAD_BYTES
        try:
            self.wfile.flush()
            self.connection.shutdown(socket.SHUT_WR)
            while budget > 0:
                seconds_left = deadline - time.monotonic()
                if seconds_left <= 0:
                    break
                self.connection.settimeout(seconds_left)
                chunk = self.connection.recv(min(65536, budget))
                if not chunk:
                    break
                budget -= len(chunk)
        except OSError:
            pass
        finally:
            try:
                self.connection.settimeout(self.timeout)
            except OSError:
                pass

    def send_json(self, status, payload, extra_headers=None):
        body = json.dumps(payload).encode("utf-8")
        try:
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for header_name, header_value in (extra_headers or {}).items():
                self.send_header(header_name, str(header_value))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # The browser tab was closed during the reply: nobody is left to answer.
            self.close_connection = True
            sys.stderr.write("  (the browser closed the connection before the reply was sent)\n")

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()

    def log_message(self, format, *args):
        # Print the path without its query, so file names never end up in the log.
        # Guard command/path because idle socket timeouts fire before parse_request().
        command = getattr(self, "command", "-") or "-"
        path = urlsplit(getattr(self, "path", "") or "").path
        status = args[1] if len(args) > 1 else (args[0] if args else "")
        sys.stderr.write(f"  {command} {path} -> {status}\n")

    # ------------------------------------------------------------------ routes
    def do_GET(self):
        if not self.host_allowed():
            return self.send_json(403, {"error": "This server only answers pages on this computer."})
        if self.path_is_odd():
            return self.send_json(404, {"error": "Not found."})
        path = urlsplit(self.path).path
        if path == "/api/health":
            return self.send_json(200, {"ok": True})
        if path == "/api/examples":
            return self.send_json(200, [{k: e[k] for k in ("id", "title", "description", "file")}
                                        for e in EXAMPLES_BY_ID.values()])
        if path.startswith("/api/examples/"):
            example = EXAMPLES_BY_ID.get(path.removeprefix("/api/examples/"))
            if example is None:
                return self.send_json(404, {"error": "There is no example with that name."})
            try:
                with open(os.path.join(PROJECT_FOLDER, example["file"]), "rb") as f:
                    body = f.read()
            except OSError:
                return self.send_json(503, {"ok": False, "error": "That example file is unavailable. "
                                            "Choose another example or upload your own CSV."})
            self.send_response(200)
            self.send_header("Content-Type", "text/csv; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return None
        if path.startswith("/api/radar/"):
            return self.radar_get(path)
        if path.startswith("/api/game/"):
            return self.game_get(path)
        if path == "/api/live/status":
            # A stopped detector is a normal answer (200), not a server failure.
            return self.send_json(200, {"ok": True, "available": os.path.isfile(LIVE_MODEL),
                                        **live_records.read_status(time.time_ns() // 1000)})
        if path.startswith("/api/"):
            return self.send_json(404, {"error": "Unknown API address."})
        if not os.path.isfile(os.path.join(BUILD_FOLDER, "index.html")):
            return self.send_json(503, {"error": "The web page hasn't been built yet. "
                                        "Run: npm --prefix frontend run build"})
        if path == "/play":
            self.path = "/index.html"
        return super().do_GET()     # the built page and its files (no path can leave dist)

    def do_POST(self):
        body_complete = False
        try:
            if not self.host_allowed() or not self.origin_allowed():
                return self.send_json(403, {"error": "This server only answers pages on this computer."})
            url = urlsplit(self.path)
            if url.path.startswith(("/api/radar/", "/api/game/")):
                body_complete = True     # json_post reads (or safely discards) its own body
                return self.json_post(url.path)
            if url.path not in ("/api/predict", "/api/explain"):
                return self.send_json(404, {"error": "Unknown API address."})
            # Requiring text/csv also means a page on another website can't send a file here
            # without the browser asking first, and this server never says yes to that.
            if self.headers.get_content_type() != "text/csv":
                return self.send_json(415, {"error": "Send the file as text/csv."})
            model_id = parse_qs(url.query).get("model", [""])[0]
            if model_id not in MODELS_BY_ID:
                return self.send_json(400, {"error": f"Unknown model '{model_id}'."})
            if url.path == "/api/explain" and model_id != explain_tree.MODEL_ID:
                return self.send_json(400, {"error": "An explanation is available only for the single "
                                            f"decision tree, '{explain_tree.MODEL_ID}'."})
            sizes = self.headers.get_all("Content-Length", [])
            if len(sizes) > 1 or "Transfer-Encoding" in self.headers:
                return self.send_json(400, {"error": "Send one Content-Length for the CSV file."})
            try:
                length = int(sizes[0]) if sizes and re.fullmatch(r"[0-9]+", sizes[0]) else -1
            except ValueError:
                length = -1
            if length < 0:
                return self.send_json(411, {"error": "The upload had no size."})
            if length > MAX_UPLOAD_BYTES:
                return self.send_json(413, {"error": f"The file is larger than {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."})

            model = MODELS_BY_ID[model_id]
            about = {"model": {"id": model_id, "name": model["name"]}}
            if not ANALYSIS_SLOTS.acquire(timeout=60):
                if not self.drain_body(length):
                    body_complete = True
                    self.close_connection = True
                    return None      # the upload stalled or dropped: just close quietly
                body_complete = True
                return self.send_json(503, {"ok": False, **about,
                                            "error": "the server is busy with other files. Try again in a moment."})
            try:
                data = self.read_body(length)
                body_complete = True
                if len(data) != length:
                    return self.send_json(400, {"ok": False, **about, "error": "the upload was cut off. Try again."})
                work = explain if url.path == "/api/explain" else analyze
                result = work(data, model_id)
                return self.send_json(200, {"ok": True, **result})
            except predict_csv.ModelError as error:
                # The user can still view the dashboard and try another model.
                print(f"Model {model_id} unavailable: {error}", file=sys.stderr)
                return self.send_json(503, {"ok": False, **about, "error": "This model is unavailable. "
                                            "Try another model or check the Python terminal for details."})
            except predict_csv.InputError as error:
                # The file was checked and can't be used: a normal answer, not a server failure,
                # so it is sent with status 200 and "ok": false (and the browser console stays clean).
                about["model"]["name"] = getattr(error, "model_name", model["name"])
                return self.send_json(200, {"ok": False, **about, "error": str(error),
                                            "columns": getattr(error, "columns", None)})
            except TimeoutError:
                return self.send_json(408, {"ok": False, **about, "error": "the upload took too long. Try again."})
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                # The browser closed or aborted mid-upload: close quietly without a 500 traceback.
                body_complete = True
                self.close_connection = True
                sys.stderr.write("  (the browser closed the connection during the upload)\n")
                return None
            except Exception:                                  # a bug, not a bad file
                traceback.print_exc()
                return self.send_json(500, {"ok": False, **about, "error": "The server hit an unexpected "
                                            "problem. The details are in the terminal where it is running."})
            finally:
                ANALYSIS_SLOTS.release()
        finally:
            if not body_complete:
                self.lingering_close()

    # ------------------------------------------------------- small JSON requests
    def read_json_body(self):
        """Read a small JSON object (radar and game requests). Never accepts files.

        Returns (value, None) or (None, (status, message)). Requiring application/json
        also means a page on another website can't send this without the browser first
        asking permission (a "preflight"), which this server never grants.
        """
        if self.headers.get_content_type() != "application/json":
            return None, (415, "Send JSON (Content-Type: application/json).")
        sizes = self.headers.get_all("Content-Length", [])
        if len(sizes) != 1 or "Transfer-Encoding" in self.headers or not re.fullmatch(r"[0-9]+", sizes[0]):
            return None, (411, "Send one Content-Length with the request.")
        length = int(sizes[0])
        if length > MAX_JSON_BYTES:
            return None, (413, "The request is too large.")
        try:
            data = self.read_body(length, JSON_DEADLINE_SECONDS)
        except (TimeoutError, OSError):
            return None, (408, "The request took too long.")
        if len(data) != length:
            return None, (400, "The request was cut off.")
        try:
            value = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return None, (400, "The request is not valid JSON.")
        if not isinstance(value, dict):
            return None, (400, "Send a JSON object.")
        return value, None

    def json_post(self, path):
        """POST routes that take a small JSON object."""
        value, problem = self.read_json_body()
        if problem is not None:
            self.send_json(problem[0], {"ok": False, "error": problem[1]})
            return self.lingering_close()    # any unread bytes must not reset the reply
        if path == "/api/radar/control":
            return self.radar_control(value)
        if path == "/api/game/submit":
            return self.game_submit(value)
        if path == "/api/game/reset":
            return self.send_json(200, GAME.reset())
        return self.send_json(404, {"ok": False, "error": "Unknown API address."})

    # ------------------------------------------------------------- Attack Radar
    def radar_get(self, path):
        try:
            if path == "/api/radar/info":
                return self.send_json(200, RADAR.info())
            if path == "/api/radar/state":
                after = parse_qs(urlsplit(self.path).query).get("after", ["0"])[0]
                if not re.fullmatch(r"[0-9]{1,7}", after):
                    return self.send_json(400, {"ok": False, "error": "'after' must be a whole number."})
                return self.send_json(200, RADAR.player().snapshot(int(after)))
        except radar_live.RadarUnavailable as error:
            print(error, file=sys.stderr)
            return self.send_json(503, {"ok": False, "error": "The Attack Radar is unavailable. "
                                        "The details are in the terminal where the server runs."})
        return self.send_json(404, {"error": "Unknown API address."})

    def radar_control(self, value):
        action, speed = value.get("action"), value.get("speed")
        if speed is not None and (type(speed) is not int or speed not in radar_live.SPEEDS):
            return self.send_json(400, {"ok": False, "error": "speed must be 1, 2 or 5."})
        try:
            player = RADAR.player()
            if action == "start":
                return self.send_json(200, player.start(speed))
            if action == "pause":
                return self.send_json(200, player.pause())
            if action == "reset":
                return self.send_json(200, player.reset())
            if action == "speed" and speed is not None:
                return self.send_json(200, player.set_speed(speed))
        except radar_live.RadarUnavailable as error:
            print(error, file=sys.stderr)
            return self.send_json(503, {"ok": False, "error": "The Attack Radar is unavailable. "
                                        "The details are in the terminal where the server runs."})
        return self.send_json(400, {"ok": False, "error": "action must be start, pause, reset or speed."})

    # --------------------------------------------------------- Sneak Past the AI
    def game_get(self, path):
        if path == "/api/game/info":
            info = GAME.info(classroom_url=CLASSROOM_URL)
            info["radarAvailable"] = radar_live.assets_available()
            return self.send_json(200, info)
        if path == "/api/game/leaderboard":
            return self.send_json(200, GAME.leaderboard())
        return self.send_json(404, {"ok": False, "error": "Unknown API address."})

    def game_submit(self, value):
        client_key = self.client_address[0] if self.client_address else HOST
        try:
            return self.send_json(200, GAME.submit(value, client_key=client_key))
        except radar_game.RateLimitError as error:
            return self.send_json(
                429,
                {"ok": False, "error": str(error), "retry_after_seconds": error.retry_after_seconds},
                extra_headers={"Retry-After": error.retry_after_seconds},
            )
        except radar_game.GameInputError as error:
            return self.send_json(400, {"ok": False, "error": str(error)})
        except radar_live.RadarUnavailable as error:
            print(error, file=sys.stderr)
            return self.send_json(503, {"ok": False, "error": "The Attack Radar model is unavailable. "
                                        "The details are in the terminal where the server runs."})


class ClassroomGameHandler(DashboardHandler):
    """Restricted LAN handler started ONLY with --classroom.

    Exposes strictly the phone join page (/play and built static assets) plus the
    three public game endpoints (/api/game/info, /api/game/leaderboard, /api/game/submit).
    Every other dashboard route (CSV uploads, examples, radar controls, health, game
    reset) is unreachable here and stays bound to 127.0.0.1.
    """

    server_version = "NIDS-classroom"
    # Accept a syntactically valid host[:port] without whitespace or path chars.
    _HOST_RE = re.compile(r"^[A-Za-z0-9.\[\]-]+(:[0-9]{1,5})?$")

    def host_allowed(self):
        host = self.headers.get("Host", "").strip()
        return bool(host and self._HOST_RE.fullmatch(host))

    def origin_allowed(self):
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        host = self.headers.get("Host", "").strip().lower()
        return origin.lower() == f"http://{host}"

    def _classroom_static_allowed(self, path):
        return path in ("/", "/play", "/favicon.svg") or path.startswith("/assets/")

    def do_HEAD(self):
        if not self.host_allowed():
            return self.send_json(403, {"ok": False, "error": "Invalid Host header."})
        if self.path_is_odd():
            return self.send_json(404, {"ok": False, "error": "Not found."})
        path = urlsplit(self.path).path
        if not self._classroom_static_allowed(path):
            return self.send_json(404, {"ok": False, "error": "Not available in classroom mode."})
        if path in ("/", "/play"):
            if not os.path.isfile(os.path.join(BUILD_FOLDER, "index.html")):
                return self.send_json(503, {"ok": False, "error": "The web page hasn't been built yet."})
            self.path = "/index.html"
        return SimpleHTTPRequestHandler.do_HEAD(self)

    def do_GET(self):
        if not self.host_allowed():
            return self.send_json(403, {"ok": False, "error": "Invalid Host header."})
        if self.path_is_odd():
            return self.send_json(404, {"ok": False, "error": "Not found."})
        path = urlsplit(self.path).path
        if path == "/api/game/info":
            return self.game_get(path)
        if path == "/api/game/leaderboard":
            return self.send_json(200, GAME.leaderboard())
        if path == "/":
            self.send_response(302)
            self.send_header("Location", "/play")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
        if not self._classroom_static_allowed(path):
            return self.send_json(404, {"ok": False, "error": "Not available in classroom mode."})
        if not os.path.isfile(os.path.join(BUILD_FOLDER, "index.html")):
            return self.send_json(503, {"ok": False, "error": "The web page hasn't been built yet. "
                                        "Run: npm --prefix frontend run build"})
        if path == "/play":
            self.path = "/index.html"
        return SimpleHTTPRequestHandler.do_GET(self)

    def do_POST(self):
        body_complete = False
        try:
            if not self.host_allowed() or not self.origin_allowed():
                return self.send_json(403, {"ok": False, "error": "Request origin is not allowed."})
            path = urlsplit(self.path).path
            if path != "/api/game/submit":
                return self.send_json(404, {"ok": False, "error": "Not available in classroom mode."})
            body_complete = True
            value, problem = self.read_json_body()
            if problem is not None:
                self.send_json(problem[0], {"ok": False, "error": problem[1]})
                return self.lingering_close()
            return self.game_submit(value)
        finally:
            if not body_complete:
                self.lingering_close()


def frontend_is_stale():
    from package_submission import frontend_files
    try:
        frontend_files()
    except ValueError:
        return True
    return False


def build_frontend():
    npm = shutil.which("npm")
    if npm is None:
        sys.exit("ERROR: the web page needs building, but npm (Node.js) was not found.")
    if not os.path.isdir(os.path.join(FRONTEND_FOLDER, "node_modules")):
        print("Installing the web page's packages (first time only)...")
        subprocess.run([npm, "ci", "--no-fund", "--no-audit"], cwd=FRONTEND_FOLDER, check=True)
    print("Building the web page...")
    subprocess.run([npm, "run", "build"], cwd=FRONTEND_FOLDER, check=True)


def main():
    global CLASSROOM_URL
    parser = argparse.ArgumentParser(description="Serve the React dashboard and its local API.")
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser window")
    parser.add_argument("--no-build", action="store_true", help="never rebuild the web page")
    parser.add_argument("--classroom", action="store_true",
                        help="expose ONLY the 'Sneak Past the AI' game on the local network (off by default)")
    parser.add_argument("--classroom-port", type=int, default=CLASSROOM_PORT,
                        help=f"LAN port for --classroom game server (default: {CLASSROOM_PORT})")
    parser.add_argument("--classroom-host", default=None,
                        help="override the printed LAN IP/hostname for the --classroom QR code URL")
    args = parser.parse_args()

    if args.classroom and not radar_live.assets_available():
        sys.exit("The classroom game needs the optional Radar files.")

    if args.classroom and not (1024 <= args.classroom_port <= 65535 and args.classroom_port != PORT):
        sys.exit(f"ERROR: --classroom-port must be between 1024 and 65535 and different from {PORT}.")

    if not args.no_build and frontend_is_stale():
        try:
            build_frontend()
        except subprocess.CalledProcessError:
            sys.exit("ERROR: building the web page failed (see the messages above).")
    # Load each model on its first prediction. One unavailable model should not
    # prevent anyone from opening the saved charts or using the other models.
    handler = functools.partial(DashboardHandler, directory=BUILD_FOLDER)
    try:
        server = LocalServer((HOST, PORT), handler)
    except OSError:
        sys.exit(f"ERROR: port {PORT} is already in use, so the dashboard is probably running "
                 f"already.\nOpen http://{HOST}:{PORT}/ in your browser, or stop the other copy "
                 "with Ctrl+C in its window and run this command again.")

    classroom_server = None
    classroom_thread = None
    CLASSROOM_URL = None
    if args.classroom:
        lan_ip = args.classroom_host or detect_lan_ip()
        classroom_handler = functools.partial(ClassroomGameHandler, directory=BUILD_FOLDER)
        try:
            classroom_server = LocalServer(("0.0.0.0", args.classroom_port), classroom_handler)
        except OSError:
            server.server_close()
            sys.exit(f"ERROR: classroom port {args.classroom_port} is already in use. "
                     "Choose another with --classroom-port.")
        CLASSROOM_URL = f"http://{lan_ip}:{args.classroom_port}/play"
        classroom_thread = threading.Thread(target=classroom_server.serve_forever, daemon=True)
        classroom_thread.start()

    url = f"http://{HOST}:{PORT}/"
    print(f"Dashboard and API running at {url}  (only this computer can reach it)", flush=True)
    if classroom_server is not None:
        print("", flush=True)
        print("Classroom game mode ON (phones on the same local network):", flush=True)
        print(f"  Join URL (QR code):  {CLASSROOM_URL}", flush=True)
        print("  Exposed on LAN:      ONLY /play and /api/game/info, /leaderboard, /submit (no file uploads)", flush=True)
        print(f"  Loopback-only:       All dashboard, CSV upload, radar, and reset controls stay on {url}", flush=True)
        print("  Wi-Fi note:          Some university Wi-Fi networks block device-to-device traffic", flush=True)
        print("                       (client isolation). If phones cannot connect, use a phone hotspot.", flush=True)
        print("", flush=True)
    print("Press Ctrl+C to stop.", flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        if classroom_server is not None:
            classroom_server.shutdown()
            classroom_server.server_close()
        if classroom_thread is not None:
            classroom_thread.join(timeout=5)
        CLASSROOM_URL = None
        server.server_close()


if __name__ == "__main__":
    main()
