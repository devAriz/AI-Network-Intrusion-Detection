"""Attack Radar replay engine: plays the recorded Friday flows back in time order.

The dashboard asks this module what has "happened" so far (it polls about four times
a second). Each flow is judged by the frozen radar forest only when its moment in the
replay arrives, so the page really does watch the model decide flow by flow.

What this module never does: train, tune, change the 0.25 threshold, or write any file.
It checks frozen code, development data, library versions and the model against
freeze.json. Only the Python patch level may differ for dashboard predictions.

Scope: recorded CIC-IDS2017 lab traffic, port scans only. It is not a live network
monitor and it does not detect other kinds of attack.
"""

import csv
import hashlib
import json
import re
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RADAR_FOLDER = ROOT / "artifacts" / "radar_v1"
REPLAY_CSV = ROOT / "data" / "prepared" / "cicids2017" / "replay_stream.csv"
REPLAY_INFO = RADAR_FOLDER / "replay.json"
TEST_RESULTS = RADAR_FOLDER / "test_results.json"

SPEEDS = (1, 2, 5)                 # replay speeds the page offers
MAX_EVENTS_PER_ANSWER = 500        # keeps one polling answer small, even after a long pause
BURST_ALERTS = 10                  # this many alerts ...
BURST_WINDOW_MS = 5_000            # ... within 5 seconds of replay time counts as a "burst"
SCOPE = ("Port scans only. Recorded CIC-IDS2017 lab traffic (Friday 7 July 2017), "
         "replayed on this computer. Not a live network.")

# The answer columns. They are used for checking the model's answer, never as inputs.
NOT_INPUTS = ("offset_ms", "true_label", "attack_type")


class RadarUnavailable(Exception):
    """The frozen model or the replay file could not be loaded or failed a check."""


def text_sha256(path):
    # Same rule as the radar's own checks: hash text with Windows line endings
    # turned into Unix ones, so a Git checkout on Windows still matches.
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _ensure_root_on_path():
    # Ensure sibling radar modules (radar_evaluate, radar_features) import from this
    # module's folder regardless of the caller's current working directory.
    folder = str(ROOT)
    if folder not in sys.path:
        sys.path.insert(0, folder)


class RadarModel:
    """The frozen forest plus its threshold. score() returns the class 1 (port scan)
    probability for each flow; a flow is an alert when its score is >= threshold."""

    def __init__(self, model, features, threshold):
        self.model = model
        self.features = list(features)
        self.threshold = float(threshold)
        self._lock = threading.Lock()    # one prediction at a time keeps CPU use predictable

    def score(self, rows):
        """rows: a list of dicts that hold (at least) the 12 radar inputs."""
        if not rows:
            return []
        import pandas as pd
        _ensure_root_on_path()
        from radar_features import features
        # radar_features.features() picks the 12 inputs by name, in frozen order, and checks
        # they are whole non-negative numbers. Any other column is simply never passed on.
        table = features(pd.DataFrame([{name: row[name] for name in self.features} for row in rows]))
        with self._lock:
            return [float(value) for value in self.model.predict_proba(table)[:, 1]]

    def is_alert(self, score):
        # ">=" exactly as frozen: a score equal to the threshold is an alert.
        return score >= self.threshold


_model = None
_model_lock = threading.Lock()


def assets_available():
    """Check presence without loading the model or importing ML libraries."""
    return all(path.is_file() for path in (
        REPLAY_CSV, REPLAY_INFO, TEST_RESULTS, REPLAY_CSV.with_name("development.csv.gz"),
        RADAR_FOLDER / "development.json", RADAR_FOLDER / "model.joblib", RADAR_FOLDER / "freeze.json",
    ))


def _verify_for_prediction():
    """Mirror radar_evaluate.verify_freeze while allowing Python 3.12 patch updates."""
    import joblib
    from radar_data import sha256
    from radar_features import FEATURES
    from radar_train import BUNDLE, FREEZE, inputs

    lock = json.loads(FREEZE.read_text(encoding="utf-8"))
    current = inputs()
    for versions in (current["versions"], lock["versions"]):
        if not re.fullmatch(r"3\.12\.[0-9]+", versions["python"]):
            raise ValueError("Freeze mismatch: Python 3.12.x required")
    current["versions"]["python"] = lock["versions"]["python"]
    for field, value in current.items():
        if lock[field] != value:
            raise ValueError(f"Freeze mismatch: {field}")
    if lock["features"] != FEATURES or lock["model_sha256"] != sha256(BUNDLE):
        raise ValueError("Changed features or model")
    bundle = joblib.load(BUNDLE)
    if (bundle["features"] != FEATURES or bundle["threshold"] != lock["threshold"]
            or bundle["positive_class"] != lock["positive_class"] or lock["positive_class"] != 1
            or list(bundle["model"].classes_) != [0, 1]
            or list(bundle["model"].feature_names_in_) != FEATURES):
        raise ValueError("Inconsistent model metadata")
    return bundle


def load_model():
    """Load and verify the frozen radar once, then reuse it. Raises RadarUnavailable.

    Failures are not cached, so a transient first-load DLL block (for example from
    Windows Application Control) can succeed on the next request.
    """
    global _model
    with _model_lock:
        if _model is None:
            try:
                # Imported here so the rest of the dashboard still starts if the
                # machine learning libraries are missing or blocked.
                _ensure_root_on_path()
                bundle = _verify_for_prediction()
                _model = RadarModel(bundle["model"], bundle["features"], bundle["threshold"])
            except Exception as error:   # any failure means: do not use the radar
                raise RadarUnavailable(
                    f"The frozen radar model could not be loaded ({type(error).__name__}: {error})."
                ) from error
        return _model


def load_replay_rows(path=REPLAY_CSV, info_path=REPLAY_INFO, features=None):
    """Read replay_stream.csv in file order after checking it against replay.json."""
    info = json.loads(Path(info_path).read_text(encoding="utf-8"))
    if text_sha256(path) != info["csv_sha256_lf"]:
        raise RadarUnavailable("replay_stream.csv does not match the checksum in replay.json.")
    if features is None:
        _ensure_root_on_path()
        from radar_features import FEATURES as features
    rows = []
    with open(path, newline="", encoding="utf-8") as handle:
        for record in csv.DictReader(handle):
            rows.append({
                "offset_ms": int(record["offset_ms"]),
                "features": {name: int(record[name]) for name in features},
                "truth": record["true_label"],          # "Normal" or "Suspicious"
                "attack_type": record["attack_type"],   # "BENIGN" or "Portscan"
            })
    if len(rows) != info["rows"]:
        raise RadarUnavailable("replay_stream.csv has an unexpected number of rows.")
    # The file is already in time order (ties keep file order); check rather than sort.
    if any(later["offset_ms"] < earlier["offset_ms"] for earlier, later in zip(rows, rows[1:])):
        raise RadarUnavailable("replay_stream.csv is not in time order.")
    return rows, info


def outcome(predicted, truth):
    """Names the four cases the page counts."""
    if truth == "Suspicious":
        return "caught" if predicted == "Suspicious" else "missed"
    return "false_alarm" if predicted == "Suspicious" else "correct_normal"


class ReplayPlayer:
    """One shared replay (there is one presenter). Thread-safe.

    Time works like a video player: a virtual clock moves at 1x, 2x or 5x while playing
    and stops while paused. Nothing runs in the background. Whenever someone asks for
    the state, update() scores every flow whose time has come, in one batch.
    """

    def __init__(self, rows, score_rows, threshold, clock=time.monotonic, on_burst=None):
        self.rows = rows
        self.score_rows = score_rows          # callable: list of feature dicts -> scores
        self.threshold = float(threshold)
        self.clock = clock                    # replaceable in tests, so no test has to wait
        self.on_burst = on_burst              # called once per run, outside the lock
        self.duration_ms = rows[-1]["offset_ms"] if rows else 0
        self._lock = threading.Lock()
        self.run = 0
        self._reset_locked()

    # ----------------------------------------------------------------- controls
    def _reset_locked(self):
        self.status = "ready"
        self.speed = 1
        self._elapsed_ms = 0          # whole replay ms banked before the latest play/resume
        self._resumed_at = None       # real time of the latest play/resume, None if stopped
        self._next_row = 0
        self.events = []
        self.counts = {"processed": 0, "caught": 0, "missed": 0,
                       "false_alarms": 0, "correct_normal": 0}
        self._recent_alerts = []      # replay times of alerts inside the burst window
        self.burst = None

    def reset(self):
        with self._lock:
            self.run += 1             # tells every page to clear what it has drawn
            self._reset_locked()
            return self._snapshot_locked()

    def start(self, speed=None):
        with self._lock:
            if speed is not None:
                self._set_speed_locked(speed)
            if self.status == "finished":       # "start" after the end plays it again
                keep_speed = self.speed
                self.run += 1
                self._reset_locked()
                self.speed = keep_speed
            if self.status != "playing":
                self.status = "playing"
                self._resumed_at = self.clock()
            return self._snapshot_locked()

    def pause(self):
        burst = None
        with self._lock:
            if self.status == "playing":
                burst = self._advance_locked()   # score everything due before stopping
                if self.status == "playing":
                    self._elapsed_ms = self._clock_ms_locked()
                    self._resumed_at = None
                    self.status = "paused"
            answer = self._snapshot_locked()
        self._report_burst(burst)
        return answer

    def set_speed(self, speed):
        burst = None
        with self._lock:
            if self.status == "playing":
                burst = self._advance_locked()
            self._set_speed_locked(speed)
            answer = self._snapshot_locked()
        self._report_burst(burst)
        return answer

    def _set_speed_locked(self, speed):
        if speed not in SPEEDS:
            raise ValueError(f"speed must be one of {', '.join(map(str, SPEEDS))}")
        if self.status == "playing":
            # Bank the time played so far at the old speed, then continue at the new one.
            self._elapsed_ms = self._clock_ms_locked()
            self._resumed_at = self.clock()
        self.speed = speed

    # ----------------------------------------------------------------- playing
    def _clock_ms_locked(self):
        played = self._elapsed_ms
        if self._resumed_at is not None:
            # Round to whole integer milliseconds so binary float drift (such as
            # 0.85 + 0.05 seconds -> 899.9999999999773 ms) does not delay a due flow.
            delta_ms = round((self.clock() - self._resumed_at) * 1000.0 * self.speed)
            played += max(0, delta_ms)
        return min(played, self.duration_ms)

    def _advance_locked(self):
        """Score every flow whose replay time has arrived. Returns a new burst, if any."""
        if self.status != "playing":
            return None
        now_ms = self._clock_ms_locked()
        start = self._next_row
        stop = start
        while stop < len(self.rows) and self.rows[stop]["offset_ms"] <= now_ms:
            stop += 1
        new_burst = None
        if stop > start:
            due = self.rows[start:stop]
            scores = self.score_rows([row["features"] for row in due])
            for row, score in zip(due, scores):
                predicted = "Suspicious" if score >= self.threshold else "Normal"
                result = outcome(predicted, row["truth"])
                self.counts["processed"] += 1
                self.counts[result if result != "false_alarm" else "false_alarms"] += 1
                self.events.append({
                    "seq": len(self.events),
                    "offset_ms": row["offset_ms"],
                    "features": dict(row["features"]),
                    "score": round(score, 4),       # rounded for display; decision used the exact score
                    "predicted": predicted,
                    "truth": row["truth"],
                    "attack_type": row["attack_type"],
                    "outcome": result,
                })
                if predicted == "Suspicious":
                    new_burst = self._check_burst_locked(row["offset_ms"]) or new_burst
            self._next_row = stop
        if self._next_row >= len(self.rows):
            self.status = "finished"
            self._elapsed_ms = self.duration_ms
            self._resumed_at = None
        return new_burst

    def _check_burst_locked(self, offset_ms):
        # Keep only alerts from the last BURST_WINDOW_MS of replay time.
        self._recent_alerts.append(offset_ms)
        while self._recent_alerts and self._recent_alerts[0] <= offset_ms - BURST_WINDOW_MS:
            self._recent_alerts.pop(0)
        if self.burst is None and len(self._recent_alerts) >= BURST_ALERTS:
            self.burst = {"offset_ms": offset_ms, "alerts": len(self._recent_alerts),
                          "window_ms": BURST_WINDOW_MS, "run": self.run}
            return dict(self.burst)
        return None

    def _report_burst(self, burst):
        # The optional callback runs outside the lock, so slow code can't freeze the replay.
        if burst is not None and self.on_burst is not None:
            try:
                self.on_burst(burst)
            except Exception as error:      # an alert problem must not break the replay
                print(f"Burst alert failed: {type(error).__name__}", flush=True)

    # ----------------------------------------------------------------- answers
    def snapshot(self, start_from=0):
        """The current state plus the events numbered start_from and later."""
        with self._lock:
            burst = self._advance_locked()
            answer = self._snapshot_locked(start_from)
        self._report_burst(burst)
        return answer

    def _snapshot_locked(self, start_from=None):
        answer = {
            "ok": True,
            "run": self.run,
            "status": self.status,
            "speed": self.speed,
            "clock_ms": self._clock_ms_locked(),
            "duration_ms": self.duration_ms,
            "counts": dict(self.counts),
            "burst": dict(self.burst) if self.burst else None,
        }
        # Control answers (start, pause, reset) carry no events, so a page only ever
        # moves its event cursor forward from the polling answers and never skips one.
        if start_from is not None:
            start_from = max(0, min(int(start_from), len(self.events)))
            events = self.events[start_from:start_from + MAX_EVENTS_PER_ANSWER]
            answer.update(events=events, next=start_from + len(events),
                          more=start_from + len(events) < len(self.events))
        return answer


def summary(model, rows, info):
    """What the radar page shows before playing: replay size, rule and the saved test result."""
    metrics = json.loads(TEST_RESULTS.read_text(encoding="utf-8"))["metrics"]
    return {
        "ok": True,
        "rows": len(rows),
        "duration_ms": info["duration_ms"],
        "scans": info["portscan"],
        "normal": info["normal"],
        "first_scan_ms": info["first_scan_ms"],
        "threshold": model.threshold,
        "features": model.features,
        "speeds": list(SPEEDS),
        "burst_rule": {"alerts": BURST_ALERTS, "window_ms": BURST_WINDOW_MS},
        "scope": SCOPE,
        # The single Friday test, read from the saved report (never recomputed here).
        "test_results": {
            "accuracy": metrics["accuracy"], "precision": metrics["precision"],
            "recall": metrics["recall"], "caught": metrics["TP"], "scans": metrics["attack"],
            "false_alarms": metrics["FP"], "normal": metrics["normal"],
        },
    }


class RadarService:
    """Loads the model and the replay on first use, so the dashboard starts instantly
    and a radar problem only affects the radar pages."""

    def __init__(self):
        self._player = None
        self._info = None
        self._lock = threading.Lock()

    def _ensure(self):
        with self._lock:
            if self._player is None:
                model = load_model()
                try:
                    rows, info = load_replay_rows(features=model.features)
                except RadarUnavailable:
                    raise
                except Exception as error:
                    raise RadarUnavailable(f"The replay file could not be read ({type(error).__name__}).")
                self._player = ReplayPlayer(rows, model.score, model.threshold)
                self._info = summary(model, rows, info)
            return self._player

    def info(self):
        self._ensure()
        return self._info

    def player(self):
        return self._ensure()
