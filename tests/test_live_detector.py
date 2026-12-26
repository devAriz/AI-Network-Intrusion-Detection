"""Finished connections become windows, alerts, a status file and private recordings."""

import csv
import json
import signal
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

import live_detector
import live_records
from live_capture import RST, SYN, TCP, Packet, Tracker
from live_detector import Monitor
from live_records import Names, Recorder, write_status

SECOND = 1_000_000
LAPTOP, ATTACKER, WEBSITE = "192.168.43.10", "192.168.43.20", "8.8.8.8"


class ManyPorts:
    """Stands in for the trained model: more than 100 ports is an attack."""

    def predict_proba(self, table):
        chance = np.where(table["ports"] > 100, 0.9, 0.1)
        return np.column_stack([1 - chance, chance])


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tracker, self.names = Tracker(), Names(LAPTOP)
        self.monitor = Monitor(self.tracker, ManyPorts(), 0.30, self.names)

    def scan(self, second, ports=200, source=ATTACKER):
        for port in range(ports):
            at = int(second * SECOND) + port
            self.tracker.add(Packet(at, source, 5000, LAPTOP, port, TCP, SYN, 0))
            self.tracker.add(Packet(at, LAPTOP, port, source, 5000, TCP, RST, 0))

    def run_to(self, first, last, behind=0):
        """Step once a second, as main() does. behind = seconds of unread packets."""
        raised = []
        for second in range(first, last + 1):
            self.tracker.read_until_us = (second - behind) * SECOND
            raised += [(second, a) for a in self.monitor.step(second * SECOND)]
        return raised

    def test_nothing_happens_before_capture_starts(self):
        self.assertEqual(self.monitor.step(SECOND), [])
        self.assertEqual(self.monitor.status(SECOND)["alerts"], [])

    def test_a_scan_alerts_six_seconds_after_its_window_closes(self):
        self.run_to(0, 31)
        self.scan(32)
        (second, alert), = self.run_to(32, 100)
        self.assertEqual(second, 66)
        self.assertEqual((alert["src"], alert["dst"], alert["start_us"]),
                         (ATTACKER, LAPTOP, 30 * SECOND))
        self.assertEqual(alert["numbers"]["ports"], 200)

    def test_quiet_traffic_does_not_alert_and_a_full_window_is_reliable(self):
        self.run_to(0, 31)
        self.scan(32, ports=5)
        self.assertEqual(self.run_to(32, 66), [])
        self.assertEqual(self.monitor.last_window, dict(
            start_us=30 * SECOND, connections=5, pairs=1, alerts=0, reliable=True, reasons=[]))

    def test_the_first_window_is_marked_because_we_missed_its_beginning(self):
        self.run_to(10, 36)
        self.assertFalse(self.monitor.last_window["reliable"])

    def test_the_status_says_that_the_first_window_is_not_complete(self):
        started_late = ["the detector started part-way through"]
        self.assertEqual(self.monitor.status(10 * SECOND)["window"]["reasons"], started_late)
        self.run_to(10, 29)
        self.assertEqual(self.monitor.status(29 * SECOND)["window"]["reasons"], started_late)
        self.run_to(30, 30)
        self.assertEqual(self.monitor.status(30 * SECOND)["window"]["reasons"], [])

    def test_close_alerts_are_one_alert_and_far_ones_are_two(self):
        self.run_to(0, 1)
        self.scan(2)
        self.assertEqual(len(self.run_to(2, 91)), 1)
        self.scan(92, ports=300)             # exactly 60 seconds between the two windows
        self.assertEqual(self.run_to(92, 181), [])
        alert, = self.monitor.alerts
        self.assertEqual((alert["windows"], alert["end_us"]), (2, 120 * SECOND))
        self.scan(212)                       # 90 seconds later
        self.assertEqual(len(self.run_to(182, 260)), 1)
        self.assertEqual(len(self.monitor.alerts), 2)

    def test_a_joined_alert_becomes_the_newest(self):
        # The page only gets the newest 20, so an attack that is still going on must not sink.
        self.run_to(0, 1)
        self.scan(2)
        self.run_to(2, 31)
        for number in range(20):
            self.scan(32, source=f"192.168.43.{100 + number}")
        self.run_to(32, 61)
        self.scan(62)
        self.run_to(62, 96)
        shown = self.monitor.status(96 * SECOND)["alerts"]
        self.assertEqual((shown[0]["source"], shown[0]["windows"]), (ATTACKER, 2))
        self.assertEqual((len(shown), len(self.monitor.alerts)), (20, 21))

    def test_the_alert_time_is_read_after_the_model_has_answered(self):
        clock = [0]

        class SlowModel(ManyPorts):
            def predict_proba(self, table):
                clock[0] += 3 * SECOND     # the model needs three seconds
                return super().predict_proba(table)
        self.monitor = Monitor(self.tracker, SlowModel(), 0.30, self.names, clock=lambda: clock[0])
        self.run_to(0, 31)
        self.scan(32)
        self.run_to(32, 65)
        clock[0] = 66 * SECOND
        (second, alert), = self.run_to(66, 66)
        self.assertEqual((second, alert["raised_us"]), (66, 69 * SECOND))
        # The checks of the window and the capture still use the time at the start of the step.
        self.assertEqual(self.monitor.last_step_us, 66 * SECOND)
        self.assertTrue(self.monitor.last_window["reliable"])

    def test_two_attackers_are_two_alerts(self):
        self.run_to(0, 1)
        self.scan(2)
        self.scan(3, source="192.168.43.30")
        self.assertEqual(len(self.run_to(2, 40)), 2)

    def test_lost_packets_make_the_window_unreliable(self):
        self.run_to(0, 40)
        self.tracker.dropped = 3
        self.run_to(41, 66)
        self.assertEqual(self.monitor.last_window["reasons"], ["packets were dropped"])
        self.run_to(67, 96)   # no new losses: the next window is fine again
        self.assertTrue(self.monitor.last_window["reliable"])

    def test_a_loss_noticed_after_the_window_closed_marks_that_window_too(self):
        # Npcap's counter is read once a second, so a loss at 59.95 is only seen after 60.
        self.run_to(0, 60)
        self.tracker.dropped = 3
        self.run_to(61, 66)
        self.assertEqual((self.monitor.last_window["start_us"], self.monitor.last_window["reasons"]),
                         (30 * SECOND, ["packets were dropped"]))
        self.run_to(67, 96)
        self.assertFalse(self.monitor.last_window["reliable"])   # it may have been this one
        self.run_to(97, 126)
        self.assertTrue(self.monitor.last_window["reliable"])
        self.assertEqual(self.monitor.reasons, {})   # nothing is kept for windows already scored

    def test_a_loss_counted_while_we_are_checking_is_not_forgotten(self):
        self.run_to(0, 40)

        class Capture(Tracker):   # the capture thread adds one loss right after our first look
            looks = 0
            dropped = property(lambda self: self.count(), lambda self, value: None)

            def count(self):
                self.looks += 1
                return 0 if self.looks == 1 else 1
        tracker = Capture()
        tracker.read_until_us, self.monitor.tracker = 41 * SECOND, tracker
        self.monitor.step(41 * SECOND)
        self.monitor.step(42 * SECOND)
        self.assertEqual(self.monitor.reasons[1], {"packets were dropped"})

    def test_an_alert_says_when_its_window_was_unreliable(self):
        self.run_to(0, 31)
        self.scan(32)
        self.run_to(32, 40)
        self.tracker.dropped = 1
        self.run_to(41, 91)
        self.assertEqual(self.monitor.alerts[0]["reasons"], ["packets were dropped"])
        self.scan(92)     # joined to the first alert, whose doubt must stay visible
        self.run_to(92, 130)
        alert, = self.monitor.status(130 * SECOND)["alerts"]
        self.assertEqual((alert["windows"], alert["reasons"]), (2, ["packets were dropped"]))

    def test_a_clock_that_steps_back_still_marks_a_window(self):
        self.run_to(0, 40)
        self.monitor._distrust(61 * SECOND, 59 * SECOND, "packets were dropped")
        self.assertEqual(self.monitor.reasons, {2: {"packets were dropped"}})

    def test_a_reliable_alert_has_no_reasons(self):
        self.run_to(0, 31)
        self.scan(32)
        self.run_to(32, 66)
        self.assertEqual(self.monitor.alerts[0]["reasons"], [])

    def test_stopping_scores_the_last_windows_and_marks_them(self):
        self.run_to(0, 58)
        self.scan(58)                        # this window is over, but not scored yet
        self.run_to(59, 63)
        self.scan(63, source="192.168.43.30")   # and this one is only 3 seconds old
        self.tracker.add(Packet(63 * SECOND, WEBSITE, 1, LAPTOP, 2, TCP, SYN, 0))   # still open
        scored, score = [], self.monitor._score
        self.monitor._score = lambda window, now: scored.append(window) or score(window, now)
        alerts = self.monitor.finish(64 * SECOND)
        self.assertEqual(scored, [1, 2])
        self.assertEqual([a["src"] for a in alerts], [ATTACKER, "192.168.43.30"])
        for alert in alerts:
            self.assertEqual(alert["reasons"], ["the detector stopped part-way through"])
        self.assertEqual((self.monitor.last_window["connections"], self.tracker.open), (201, {}))
        self.assertFalse(self.monitor.last_window["reliable"])

    def test_stopping_before_anything_was_captured(self):
        self.assertEqual(self.monitor.finish(5 * SECOND), [])
        self.tracker.read_until_us = 5 * SECOND
        self.assertEqual(self.monitor.finish(5 * SECOND), [])
        self.assertFalse(self.monitor.last_window["reliable"])

    def test_running_behind_waits_for_the_packets_and_says_so(self):
        self.run_to(0, 31)
        self.scan(32)
        raised = self.run_to(32, 100, behind=20)
        self.assertEqual([second for second, _ in raised], [86])
        self.assertIn("the detector is running behind", self.monitor.last_window["reasons"])

    def test_a_sleeping_laptop_is_not_a_quiet_network(self):
        self.run_to(0, 40)
        self.run_to(200, 200)
        self.assertEqual(self.monitor.last_window["reasons"], ["the detector was paused"])

    def test_too_many_open_connections_is_unreliable(self):
        self.run_to(0, 40)
        self.tracker.open = dict.fromkeys(range(live_detector.TOO_MANY_OPEN + 1))
        self.monitor._check_capture(41 * SECOND, 41 * SECOND)
        self.assertEqual(self.monitor.reasons[1], {"too many open connections"})

    def test_status_can_be_saved_and_hides_internet_addresses(self):
        self.run_to(0, 1)
        self.scan(2, source=WEBSITE)
        self.scan(2, source=ATTACKER)
        self.run_to(2, 40)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new" / "status.json"
            write_status(self.monitor.status(40 * SECOND), path)
            text = path.read_text(encoding="utf-8")
        self.assertNotIn(WEBSITE, text)
        self.assertEqual({a["source"] for a in json.loads(text)["alerts"]},
                         {"internet device 1", ATTACKER})

    def test_a_recording_holds_the_numbers_but_no_addresses(self):
        with tempfile.TemporaryDirectory() as folder:
            place = Path(folder) / "day-one"
            self.monitor.recorder = Recorder(place, self.names)
            self.run_to(0, 1)
            self.scan(2)
            self.scan(2, ports=1, source=WEBSITE)
            self.run_to(2, 40)
            self.monitor.recorder.close()
            text = {f.stem: f.read_text(encoding="utf-8") for f in place.iterdir()}
            with self.assertRaises(SystemExit):
                Recorder(place, self.names)   # never write over an earlier recording
        for address in (LAPTOP, ATTACKER, WEBSITE):
            self.assertNotIn(address, "".join(text.values()))
        self.assertEqual(len(text["connections"].splitlines()), 1 + 201)
        alert, = csv.DictReader(text["alerts"].splitlines())
        self.assertEqual((alert["source"], alert["target"], alert["ports"]),
                         ("device-1", "this-laptop", "200.0"))
        self.assertEqual((alert["reliable"], alert["reasons"]),   # the detector's first window
                         ("False", "the detector started part-way through"))


class StatusFileTests(unittest.TestCase):
    def test_a_status_file_that_is_being_read_is_tried_again(self):
        # The last status matters most: nothing writes it again after the detector stops.
        replace, tries = live_records.os.replace, []

        def busy_twice(source, target):
            tries.append(target)
            if len(tries) < 3:
                raise PermissionError("the dashboard is reading it")
            replace(source, target)
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(live_records.os, "replace", busy_twice):
            path = Path(folder) / "status.json"
            write_status({"running": False}, path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"running": False})


class OneDetectorTests(unittest.TestCase):
    def test_a_second_detector_is_refused_until_the_first_one_ends(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(live_detector, "DATA_FOLDER", Path(folder) / "new"):
            first = live_detector.only_one_detector()
            with self.assertRaisesRegex(SystemExit, "already running"):
                live_detector.only_one_detector()
            first.close()
            live_detector.only_one_detector().close()


class StoppingTests(unittest.TestCase):
    """main() with a pretend adapter: Ctrl+C must not lose the last windows."""

    def stop_with(self, action):
        def pretend_capture(adapter, tracker, stop):
            tracker.read_until_us = live_detector.time.time_ns() // 1000
            at = tracker.read_until_us
            for port in range(200):
                tracker.add(Packet(at, ATTACKER, 5000, LAPTOP, port, TCP, SYN, 0))
            action(stop)
        with tempfile.TemporaryDirectory() as folder:
            place, saved = Path(folder), []
            with mock.patch.multiple(
                    live_detector, capture=pretend_capture, DATA_FOLDER=place,
                    find_adapter=lambda name: SimpleNamespace(name="Wi-Fi", ip=LAPTOP),
                    load_model=lambda: (ManyPorts(), 0.30), write_status=saved.append), \
                    mock.patch("sys.argv", ["live_detector.py", "--record", "test"]), \
                    mock.patch("builtins.print"):
                try:
                    live_detector.main()
                except SystemExit as error:
                    saved.append(str(error))
            with open(place / "recordings/test/alerts.csv", encoding="utf-8") as file:
                return saved, list(csv.DictReader(file))

    def setUp(self):
        for key_press in (signal.SIGINT, signal.SIGBREAK):   # main() replaces both
            self.addCleanup(signal.signal, key_press, signal.getsignal(key_press))

    def test_ctrl_c_saves_the_last_window_as_unreliable(self):
        saved, alerts = self.stop_with(lambda stop: signal.raise_signal(signal.SIGINT)
                                       or stop.wait(10))
        self.assertEqual([(a["ports"], a["reliable"]) for a in alerts], [("200.0", "False")])
        self.assertEqual((saved[-1]["running"], saved[-1]["error"]), (False, ""))
        self.assertEqual((len(saved[-1]["alerts"]), saved[-1]["adapter"]), (1, "Wi-Fi"))

    def test_a_lost_adapter_also_saves_the_last_window(self):
        def fail(stop):
            raise OSError("The network adapter stopped responding")
        saved, alerts = self.stop_with(fail)
        self.assertEqual(len(alerts), 1)
        self.assertIn("stopped responding", saved[-1])
        self.assertIn("stopped responding", saved[-2]["error"])


class ModelFileTests(unittest.TestCase):
    def test_a_missing_model_is_explained(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(SystemExit, "no live model"):
                live_detector.load_model(Path(folder))

    def test_a_changed_model_file_is_never_loaded(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "model.joblib").write_bytes(b"something else")
            (Path(folder) / "results.json").write_text('{"model_sha256": "00"}', encoding="utf-8")
            with self.assertRaisesRegex(SystemExit, "changed"):
                live_detector.load_model(Path(folder))


if __name__ == "__main__":
    unittest.main()
