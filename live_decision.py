"""Score the day-two recordings with the rule for 3 January: live version or stable-backup?

    .\\.venv312\\Scripts\\python.exe live_decision.py --attacks day-two-attacks --normal day-two-normal

The rule was fixed before any recording (documentation/LIVE_DETECTOR_PLAN.md):
  1. at least 13 of 15 attack runs alert within 60 seconds of starting, and
  2. at most 3 false alarms in at least 360 complete, reliable windows (3 hours) of normal use.
This script only reads files. It never changes a recording.
"""

import argparse
import csv
import sys
from datetime import datetime

from live_detector import SAME_ALERT_US
from live_features import WINDOW_US
from live_records import DATA_FOLDER
from live_test_attacks import LOGIN_PORT, WEB_PORT

KINDS = {"scan": "port scans", "flood": "floods", "guess": "scripted logins"}
RUNS_EACH, RUNS_NEEDED = 5, 13
ALERT_WITHIN_US = 60 * 1_000_000
QUIET_US = 120 * 1_000_000            # at least 2 quiet minutes between runs
NORMAL_WINDOWS, MOST_FALSE_ALARMS = 360, 3
CLOCK_US = 1_000_000                  # packet times and the server's clock may differ a little


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row.update({name: int(value) for name, value in row.items() if name.endswith("_us")})
    return rows


def load_recording(name):
    folder = DATA_FOLDER / "recordings" / name
    if not (folder / "windows.csv").exists():
        raise SystemExit(f"There is no recording called {name!r} in {folder.parent}.")
    recording = {part: read_rows(folder / f"{part}.csv")
                 for part in ("connections", "windows", "alerts")}
    if not recording["windows"]:
        raise SystemExit(f"The recording {name!r} has no windows.")
    starts = [window["start_us"] for window in recording["windows"]]
    place = folder.stat()   # the same for every way to write one folder's name
    return dict(recording, start_us=min(starts), end_us=max(starts) + WINDOW_US,
                folder=(place.st_dev, place.st_ino))


def overlaps(start_us, run):
    """Does the 30-second window that starts here share any time with the run?"""
    return start_us < run["end_us"] and start_us + WINDOW_US > run["start_us"]


def load_runs(recordings):
    """Every run in runs.csv, also those outside these recordings, with its start and end."""
    if not (DATA_FOLDER / "runs.csv").exists():
        raise SystemExit(f"There is no runs.csv in {DATA_FOLDER}. The practice server writes it.")
    notes = read_rows(DATA_FOLDER / "runs.csv")
    runs = []
    for i, note in enumerate(notes):
        if note["event"] != "START":
            continue
        run = dict(kind=note["kind"], settings=note["settings"], start_us=note["time_us"],
                   recording=None)
        for recording in recordings:
            if recording["start_us"] <= run["start_us"] < recording["end_us"]:
                run["recording"] = recording
        after = notes[i + 1] if i + 1 < len(notes) else None
        if after and (after["event"], after["kind"]) == ("END", note["kind"]):
            run["end_us"] = after["time_us"]
        else:
            # Guessing has no END note. It ends with its last connection to the practice server.
            # A run that began before a recording can still have its last connections in it.
            until = after["time_us"] if after else float("inf")
            seen_in = [run["recording"]] if run["recording"] else recordings
            run["end_us"] = max([c["end_us"] for recording in seen_in for c in to_server(recording)
                                 if run["start_us"] <= c["end_us"] < until], default=run["start_us"])
        runs.append(run)
    return runs


def runs_outside(recordings):
    """Runs on the same day that no recording covers. The group has to explain them."""
    first, last = min(r["start_us"] for r in recordings), max(r["end_us"] for r in recordings)
    days = {datetime.fromtimestamp(time_us / 1_000_000).date() for time_us in (first, last)}
    return [note for note in read_rows(DATA_FOLDER / "runs.csv") if note["event"] == "START"
            and not first <= note["time_us"] < last
            and datetime.fromtimestamp(note["time_us"] / 1_000_000).date() in days]


def to_server(recording):
    """Recorded connections from any device to the practice server on this laptop."""
    return [c for c in (recording["connections"] if recording else [])
            if c["target"] == "this-laptop" and int(c["port"]) in (WEB_PORT, LOGIN_PORT)]


def find_attacker(run):
    """The one device that was in contact with the practice server when the run started."""
    devices = {c["source"] for c in to_server(run["recording"])
               if c["end_us"] - float(c["seconds"]) * 1_000_000 - CLOCK_US <= run["start_us"]
               <= c["end_us"] + CLOCK_US}
    return devices.pop() if len(devices) == 1 else None


def judge(run):
    """Return (True or False, why) for one attack run."""
    if run["recording"] is None:
        return False, "the detector was not recording"
    attacker = find_attacker(run)
    if attacker is None:
        return False, "unclear who attacked"
    alerts = [a for a in run["recording"]["alerts"] if overlaps(a["start_us"], run)
              and (a["source"], a["target"]) == (attacker, "this-laptop")]
    if not alerts:
        return False, "no alert"
    reliable = [a for a in alerts if a["reliable"] == "True"]
    if not reliable:
        return False, "alert only in an unreliable window"
    wait_us = min(a["raised_us"] for a in reliable) - run["start_us"]
    return wait_us <= ALERT_WITHIN_US, f"alert after {wait_us / 1_000_000:.0f} seconds"


def count_alerts(alerts):
    """Alerts about the same two devices with no gap over 60 seconds are one, as on the page."""
    total, last_end = 0, {}
    for alert in sorted(alerts, key=lambda a: a["start_us"]):
        pair = alert["source"], alert["target"]
        if pair not in last_end or alert["start_us"] - last_end[pair] > SAME_ALERT_US:
            total += 1
        last_end[pair] = alert["start_us"] + WINDOW_US
    return total


def score_attacks(recordings):
    """Print every run. Return the reasons why this half of the rule is not met."""
    first, last = min(r["start_us"] for r in recordings), max(r["end_us"] for r in recordings)
    runs = [run for run in load_runs(recordings) if first <= run["start_us"] < last]
    problems, passed = [], dict.fromkeys(KINDS, 0)
    print("ATTACK RUNS")
    for number, run in enumerate(runs, 1):
        good, why = judge(run)
        passed[run["kind"]] += good
        time = datetime.fromtimestamp(run["start_us"] / 1_000_000)
        print(f"{number:3}  {time:%H:%M:%S}  {run['kind']:5}  {'ok  ' if good else 'MISS'}  "
              f"{why}  {run['settings']}")
    for kind, name in KINDS.items():
        count = sum(run["kind"] == kind for run in runs)
        print(f"{name.capitalize()}: {passed[kind]} of {count}")
        if count != RUNS_EACH:
            problems.append(f"the recording has {count} {name}, not {RUNS_EACH}")
    total = sum(passed.values())
    print(f"Together: {total} of {len(runs)} runs ({RUNS_NEEDED} of {RUNS_EACH * len(KINDS)} needed). "
          "The login runs were built to match the model, so they are weaker evidence.")
    if total < RUNS_NEEDED:
        problems.append(f"only {total} runs alerted in time, and {RUNS_NEEDED} are needed")
    for before, run in zip(runs, runs[1:]):
        if run["start_us"] - before["end_us"] < QUIET_US:
            problems.append(f"run {runs.index(run) + 1} started after less than 2 quiet minutes")
    if outside := runs_outside(recordings):
        times = ", ".join(f"{datetime.fromtimestamp(n['time_us'] / 1_000_000):%H:%M} {n['kind']}"
                          for n in outside)
        print(f"CHECK: {len(outside)} {'run' if len(outside) == 1 else 'runs'} on the same day "
              f"outside these recordings ({times}). No run may be left out because of its result.")
    others = [a for r in recordings for a in r["alerts"]
              if not any(overlaps(a["start_us"], run) for run in runs)]
    print(f"Alerting windows between the runs (not part of the rule): {len(others)}")
    return problems


def score_normal(recordings):
    """Print the normal-use result. Return the reasons why this half of the rule is not met."""
    problems = []
    windows = [w for r in recordings for w in r["windows"]]
    # Windows cut by starting, stopping, sleep or lost packets are marked unreliable.
    good = [w for w in windows if w["reliable"] == "True"]
    empty = sum(w["connections"] == "0" for w in good)
    # An alert in an unreliable window still counts, so bad capture can never help us.
    alarms = sum(count_alerts(r["alerts"]) for r in recordings)
    print("\nNORMAL USE")
    print(f"{len(good)} complete, reliable windows ({NORMAL_WINDOWS} needed), "
          f"{len(windows) - len(good)} left out. In {empty} of them no connection finished.")
    print(f"{alarms} false alarms (at most {MOST_FALSE_ALARMS}), from "
          f"{sum(len(r['alerts']) for r in recordings)} alerting windows.")
    if len(good) < NORMAL_WINDOWS:
        problems.append(f"only {len(good)} normal-use windows count, and {NORMAL_WINDOWS} are needed")
    if alarms > MOST_FALSE_ALARMS:
        problems.append(f"{alarms} false alarms, and at most {MOST_FALSE_ALARMS} are allowed")
    if any(overlaps(w["start_us"], run) for run in load_runs(recordings) for w in windows):
        problems.append("a test attack ran during the normal-use recording")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--attacks", nargs="+", required=True, metavar="NAME",
                        help="recordings with the 15 runs")
    parser.add_argument("--normal", nargs="+", required=True, metavar="NAME",
                        help="recordings of normal use")
    args = parser.parse_args()
    attacks = [load_recording(name) for name in args.attacks]
    normal = [load_recording(name) for name in args.normal]
    problems = score_attacks(attacks) + score_normal(normal)
    if len({r["folder"] for r in attacks + normal}) < len(attacks + normal):
        problems.append("a recording was named twice, and each one may be counted only once")
    if problems:
        print("\nRESULT: the rule is NOT met. Present stable-backup.")
        print("\n".join(f"- {problem}" for problem in problems))
        return 1
    print("\nRESULT: the rule is met. The live version may be presented.")
    print("Also check by hand: the written run sheet, the varied speeds, and that nothing in the "
          "code, model or settings changed since before day two.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
