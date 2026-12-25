"""Where the live detector keeps its files, and how it hides addresses in them.

Recordings hold one line per finished connection. Real addresses are never written:
they become this-laptop, device-1, device-2 (our own network) and internet-1, internet-2.
The folder is outside the project, because the project folder is copied to OneDrive.
"""

import csv
import json
import os
import time
from ipaddress import ip_address
from pathlib import Path

from live_features import FEATURES

DATA_FOLDER = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "NIDS-live"
STATUS_FILE = DATA_FOLDER / "status.json"


class Names:
    """Give every address a number the first time it appears."""

    def __init__(self, own_address):
        self.own, self.numbers = own_address, {"device": {}, "internet": {}}

    def _number(self, address):
        parsed = ip_address(address)
        kind = "device" if parsed.is_private or parsed.is_multicast else "internet"
        known = self.numbers[kind]
        return kind, known.setdefault(address, len(known) + 1)

    def recorded(self, address):
        """The name for files."""
        return "this-laptop" if address == self.own else "{}-{}".format(*self._number(address))

    def shown(self, address):
        """The name for the screen. Local addresses are useful there, internet ones are not."""
        if address == self.own:
            return f"this laptop ({address})"
        kind, number = self._number(address)
        return address if kind == "device" else f"internet device {number}"


class Recorder:
    """Write three small CSV files: connections, windows and alerts."""

    COLUMNS = {
        "connections": ["end_us", "source", "target", "port", "protocol", "sent", "received",
                        "seconds"],
        "windows": ["start_us", "connections", "pairs", "alerts", "reliable", "reasons"],
        "alerts": ["start_us", "raised_us", "source", "target", "chance", "reliable", "reasons",
                   *FEATURES],
    }

    def __init__(self, folder, names):
        try:
            folder.mkdir(parents=True)
        except FileExistsError:
            raise SystemExit(f"{folder} already exists. Choose a new recording name.") from None
        self.names, self.files, self.writers = names, [], {}
        for name, columns in self.COLUMNS.items():
            file = open(folder / f"{name}.csv", "w", encoding="utf-8", newline="")
            self.files.append(file)
            self.writers[name] = csv.DictWriter(file, columns)
            self.writers[name].writeheader()

    def _ends(self, row):
        return dict(source=self.names.recorded(row["src"]), target=self.names.recorded(row["dst"]))

    def connection(self, row):
        kept = {k: v for k, v in row.items() if k not in ("src", "dst")}
        self.writers["connections"].writerow({**kept, **self._ends(row)})

    def window(self, summary, alerts):
        """One line per window, and one line for every alerting pair in it."""
        reasons = "; ".join(summary["reasons"])
        self.writers["windows"].writerow({**summary, "reasons": reasons})
        for alert in alerts:
            self.writers["alerts"].writerow({
                **{k: alert[k] for k in ("start_us", "raised_us", "chance")},
                "reliable": summary["reliable"], "reasons": reasons,
                **alert["numbers"], **self._ends(alert)})
        for file in self.files:
            file.flush()  # keep what we have if the laptop is switched off

    def close(self):
        for file in self.files:
            file.close()


def write_status(status, path=STATUS_FILE):
    """Replace the file in one step, so the dashboard never reads half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(status), encoding="utf-8")
    for _ in range(5):
        try:
            return os.replace(temporary, path)
        except PermissionError:
            time.sleep(0.02)  # the dashboard is reading it at this moment


STOPPED_AFTER_US = 5 * 1_000_000   # the detector writes every second


def read_status(now_us, path=None):
    """What the Live Monitor page shows. A file that stopped changing means "stopped"."""
    path = path or STATUS_FILE
    for _ in range(5):
        try:
            status = json.loads(path.read_text(encoding="utf-8"))
            break
        except FileNotFoundError:
            return dict(running=False, error="", updated_us=None, alerts=[])
        except PermissionError:
            time.sleep(0.02)   # the detector is replacing the file at this moment
        except (OSError, ValueError):
            status = None
            break
    else:
        status = None
    if not (isinstance(status, dict) and type(status.get("updated_us")) is int
            and isinstance(status.get("alerts"), list)):
        return dict(running=False, error="The detector's status file could not be read.",
                    updated_us=None, alerts=[])
    if status.get("running") is True and abs(now_us - status["updated_us"]) > STOPPED_AFTER_US:
        status.update(error="It stopped without closing properly.", running=False)
    return dict(status, running=status.get("running") is True)


if __name__ == "__main__":
    # start_live_demo.cmd asks which adapter is being watched. Nothing is printed if none is.
    now = read_status(time.time_ns() // 1000)
    if now["running"]:
        print(now.get("adapter", "an unknown adapter"))
