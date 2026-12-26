"""Watch one network adapter and alert on noisy patterns: port scans and connection floods.

    .\\.venv312\\Scripts\\python.exe live_detector.py --list
    .\\.venv312\\Scripts\\python.exe live_detector.py --interface Wi-Fi
    .\\.venv312\\Scripts\\python.exe live_detector.py --interface Wi-Fi --record day-one

It does not find hidden malware or botnets. An alert is an estimate, not proof.
Use it only on your own network, after telling everyone connected to it.
"""

import argparse
import json
import math
import msvcrt
import re
import signal
import threading
import time
from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd

from live_capture import Tracker, capture
from live_features import FEATURES, WINDOW_US, window_of, window_table
from live_records import DATA_FOLDER, Names, Recorder, write_status
from radar_data import sha256

MODEL_FOLDER = Path(__file__).resolve().parent / "artifacts/live_v1"
SCORE_DELAY_US = 6 * 1_000_000   # 5 seconds for idle connections to end, and 1 to spare
SAME_ALERT_US = 60 * 1_000_000   # alerts closer together than this are shown as one
SLOW_US = 5 * 1_000_000
TOO_MANY_OPEN = 20_000
STARTED_LATE = "the detector started part-way through"


def load_model(folder=MODEL_FOLDER):
    """Return the trained model and its alert level, after checking the file is unchanged."""
    if not (folder / "model.joblib").exists():
        raise SystemExit("There is no live model here. live_train.py makes it from the dataset.")
    expected = json.loads((folder / "results.json").read_text(encoding="utf-8"))["model_sha256"]
    if sha256(folder / "model.joblib") != expected:
        raise SystemExit("The live model file has changed since training. It was not loaded.")
    bundle = joblib.load(folder / "model.joblib")
    if bundle["features"] != FEATURES:
        raise SystemExit("The live model expects different features.")
    return bundle["model"], bundle["threshold"]


def clock_us():
    return time.time_ns() // 1000


class Monitor:
    """Sort finished connections into 30-second windows and score each window once."""

    def __init__(self, tracker, model, threshold, names, recorder=None, clock=clock_us):
        self.tracker, self.model, self.threshold = tracker, model, threshold
        self.names, self.recorder, self.clock = names, recorder, clock
        self.rows = {}         # window number -> finished connections
        self.reasons = {}      # window number -> why its result cannot be trusted
        self.alerts = []       # the one that alerted most recently is last
        self.last_window = None
        self.next_window = self.last_step_us = None
        self.dropped = 0

    def step(self, now_us):
        """Call this about once a second. Returns the alerts raised by this step."""
        read_us = self.tracker.read_until_us
        if read_us is None:
            return []  # capture has not started yet
        if self.next_window is None:
            self.next_window, self.last_step_us = window_of(read_us), now_us
            self._distrust(read_us, read_us, STARTED_LATE)
        self._check_capture(now_us, read_us)
        # While we are behind, the time of the packets decides what is idle, not the clock.
        self.tracker.expire(read_us)
        self._collect()
        return self._score_until(window_of(read_us - SCORE_DELAY_US), now_us)

    def finish(self, now_us):
        """Score the windows still waiting when the detector stops. None of them is complete."""
        raised = self.step(now_us)
        if self.next_window is None:
            return raised  # nothing was ever captured
        self.tracker.expire(math.inf)  # every open connection ends at its last packet
        self._collect()
        last = max(self.next_window, window_of(now_us), *self.rows)
        self._distrust(self.next_window * WINDOW_US, last * WINDOW_US,
                       "the detector stopped part-way through")
        return raised + self._score_until(last + 1, now_us)

    def _collect(self):
        for row in self.tracker.take_finished():
            self.rows.setdefault(max(window_of(row["end_us"]), self.next_window), []).append(row)
            if self.recorder:
                self.recorder.connection(row)

    def _score_until(self, end, now_us):
        raised = []
        while self.next_window < end:
            raised += self._score(self.next_window, now_us)
            self.next_window += 1
        return raised

    def _distrust(self, from_us, to_us, reason):
        first = max(window_of(from_us), self.next_window)  # earlier ones are already scored
        for window in range(first, window_of(max(from_us, to_us)) + 1):
            self.reasons.setdefault(window, set()).add(reason)

    def _check_capture(self, now_us, read_us):
        since = min(read_us, self.last_step_us)
        dropped = self.tracker.dropped  # read it once, because the capture thread changes it
        if dropped > self.dropped:
            # The counter is read once a second, so the loss may belong to the window before.
            self._distrust(since - WINDOW_US, now_us, "packets were dropped")
        if now_us - read_us > SLOW_US:
            self._distrust(since, now_us, "the detector is running behind")
        if now_us - self.last_step_us > SLOW_US:
            self._distrust(since, now_us, "the detector was paused")
        if len(self.tracker.open) > TOO_MANY_OPEN:
            self._distrust(since, now_us, "too many open connections")
        self.dropped, self.last_step_us = dropped, now_us

    def _score(self, window, now_us):
        rows, reasons = self.rows.pop(window, []), sorted(self.reasons.pop(window, ()))
        found, pairs = [], 0
        if rows:
            table = window_table(pd.DataFrame(rows))
            pairs, chances = len(table), self.model.predict_proba(table[FEATURES])[:, 1]
            # An alert exists only now. now_us is from before the model did its work.
            raised_us = max(now_us, self.clock())
            for (key, numbers), chance in zip(table.iterrows(), chances):
                if chance >= self.threshold:
                    found.append(dict(src=key[0], dst=key[1], start_us=window * WINDOW_US,
                                      raised_us=raised_us, chance=round(float(chance), 3),
                                      reasons=reasons,  # empty if the window was reliable
                                      numbers=numbers.round(3).to_dict()))
        self.last_window = dict(start_us=window * WINDOW_US, connections=len(rows), pairs=pairs,
                                alerts=len(found), reliable=not reasons, reasons=reasons)
        if self.recorder:
            self.recorder.window(self.last_window, found)
        return [alert for alert in found if self._add_alert(alert)]

    def _add_alert(self, alert):
        """Join an alert to the one before it if they are close. Returns True for a new one."""
        end_us = alert["start_us"] + WINDOW_US
        for old in reversed(self.alerts):
            if (old["src"], old["dst"]) == (alert["src"], alert["dst"]):
                if alert["start_us"] - old["end_us"] <= SAME_ALERT_US:
                    old.update(end_us=end_us, windows=old["windows"] + 1,
                               reasons=sorted({*old["reasons"], *alert["reasons"]}))
                    if alert["chance"] > old["chance"]:
                        old.update(chance=alert["chance"], numbers=alert["numbers"])
                    # Only the newest ones are shown, so an attack that goes on must not sink.
                    self.alerts = [a for a in self.alerts if a is not old] + [old]
                    return False
                break
        self.alerts = [*self.alerts[-49:], dict(alert, end_us=end_us, windows=1)]
        return True

    def status(self, now_us, running=True, error=""):
        read_us = self.tracker.read_until_us or now_us
        window = window_of(read_us)
        # Before the first step nothing has been captured yet, so this window is not complete.
        reasons = [STARTED_LATE] if self.next_window is None else self.reasons.get(window, ())
        return dict(
            running=running, error=error, updated_us=now_us,
            lag_seconds=round(max(0, now_us - read_us) / 1_000_000, 1),
            dropped=self.tracker.dropped, open_connections=len(self.tracker.open),
            window=dict(start_us=window * WINDOW_US, connections=len(self.rows.get(window, [])),
                        reasons=sorted(reasons)),
            last_window=self.last_window, recording=bool(self.recorder),
            alerts=[{**{k: v for k, v in alert.items() if k not in ("src", "dst")},
                     "source": self.names.shown(alert["src"]),
                     "target": self.names.shown(alert["dst"])} for alert in self.alerts[::-1][:20]])


def find_adapter(name):
    from scapy.all import conf
    adapters = [a for a in conf.ifaces.values() if a.ip]
    if name is None:
        print("\n".join(f"{a.name}  ({a.ip})" for a in adapters))
        return None
    for adapter in adapters:
        if adapter.name.lower() == name.lower():
            return adapter
    raise SystemExit(f"No adapter called {name!r}. Use --list to see the names.")


def only_one_detector():
    """Two detectors would overwrite each other's status file, so the second one stops here."""
    DATA_FOLDER.mkdir(parents=True, exist_ok=True)
    lock = open(DATA_FOLDER / "detector.lock", "w")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        lock.close()
        raise SystemExit("A detector is already running. Stop it with Ctrl+C in its window "
                         "before starting another one.") from None
    return lock  # Windows frees it when this file is closed, even after a crash


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--list", action="store_true", help="show the network adapters and stop")
    parser.add_argument("--interface", default="Wi-Fi", help="adapter name from --list")
    parser.add_argument("--record", metavar="NAME", help="also save finished connections")
    parser.add_argument("--minutes", type=float, help="stop by itself after this long")
    args = parser.parse_args()
    if args.record and not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", args.record):
        raise SystemExit("Use only letters, digits, - and _ in the recording name.")
    adapter = find_adapter(None if args.list else args.interface)
    if adapter is None:
        return
    model, threshold = load_model()
    lock = only_one_detector()
    names, tracker, stop, failures = Names(adapter.ip), Tracker(), threading.Event(), []
    # Ctrl+C only sets a flag, so it can never cut the scoring of a window in half.
    for key_press in (signal.SIGINT, signal.SIGBREAK):
        signal.signal(key_press, lambda *_: stop.set())
    recorder = Recorder(DATA_FOLDER / "recordings" / args.record, names) if args.record else None
    monitor = Monitor(tracker, model, threshold, names, recorder)

    def read_packets():
        try:
            capture(adapter, tracker, stop)
        except Exception as error:  # reported below, so a dead capture never looks quiet
            failures.append(str(error) or type(error).__name__)

    def announce(alerts):
        for alert in alerts:
            numbers, doubt = alert["numbers"], ", ".join(alert["reasons"])
            print(f"{datetime.now():%H:%M:%S}  ALERT  {names.shown(alert['src'])} -> "
                  f"{names.shown(alert['dst'])}: {numbers['connections']:.0f} connections to "
                  f"{numbers['ports']:.0f} ports in 30 seconds"
                  + (f" (unreliable: {doubt})" if doubt else ""), flush=True)

    def save_status(now_us, **changes):
        write_status(dict(monitor.status(now_us, **changes), adapter=adapter.name))

    reader = threading.Thread(target=read_packets, daemon=True)
    reader.start()
    print(f"Watching {adapter.name} ({adapter.ip}). Press Ctrl+C to stop.")
    finish = time.monotonic() + args.minutes * 60 if args.minutes else float("inf")
    try:
        while not (failures or stop.is_set()) and time.monotonic() < finish:
            now_us = time.time_ns() // 1000
            announce(monitor.step(now_us))
            save_status(now_us)
            stop.wait(1)
    finally:
        stop.set()
        reader.join(5)
        now_us = time.time_ns() // 1000
        announce(monitor.finish(now_us))
        save_status(now_us, running=False, error="; ".join(failures))
        if recorder:
            recorder.close()
        lock.close()
    if failures:
        raise SystemExit(f"Capture stopped: {failures[0]}")
    print("Detector stopped.")


if __name__ == "__main__":
    main()
