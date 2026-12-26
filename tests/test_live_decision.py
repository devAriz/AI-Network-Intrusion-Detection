"""The 3 January rule, tried on made-up recordings written by the detector's own Recorder."""

import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import live_decision
from live_features import FEATURES
from live_records import Names, Recorder
from live_test_attacks import LOGIN_PORT, WEB_PORT, save_note

SECOND = 1_000_000
DAY = 1_798_900_200 * SECOND          # any whole number of 30-second windows
GAP = 240                             # seconds between two run starts
LAPTOP, ATTACKER, PHONE = "192.168.43.10", "192.168.43.20", "192.168.43.30"
SHEET = [kind for kind in ("scan", "flood", "guess") for _ in range(5)]


class DecisionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.enterContext(mock.patch.object(live_decision, "DATA_FOLDER", self.folder))

    # ------------------------------------------------------------ making the recordings
    def note(self, second, event, kind):
        with mock.patch("time.time_ns", return_value=(DAY + int(second * SECOND)) * 1000), \
                contextlib.redirect_stdout(io.StringIO()):
            save_note(event, kind, "", self.folder / "runs.csv")

    def record(self, name, first, windows, alerts=(), contacts=(), unreliable=()):
        """alerts: (window number, source, seconds from DAY when raised). contacts: (second, source, port)."""
        recorder = Recorder(self.folder / "recordings" / name, Names(LAPTOP))
        for second, source, port in contacts:
            recorder.connection(dict(src=source, dst=LAPTOP, port=port, protocol=6, sent=20, received=20,
                                     end_us=DAY + int((second + 0.1) * SECOND), seconds=0.2))
        for number in range(first, first + windows):
            start, found = DAY + number * 30 * SECOND, [a for a in alerts if a[0] == number]
            doubt = ["packets were dropped"] if number in unreliable else []
            recorder.window(
                dict(start_us=start, connections=5, pairs=1, alerts=len(found), reliable=not doubt,
                     reasons=doubt),
                [dict(src=source, dst=LAPTOP, start_us=start, chance=0.9, numbers=dict.fromkeys(FEATURES, 1),
                      raised_us=DAY + int(raised * SECOND)) for _, source, raised in found])
        recorder.close()

    def attacks(self, sheet=SHEET, gap=GAP, missed=(), late=(), unreliable=(), quiet_start=(), crowd=()):
        """One recording with every run on the sheet. A run starts 5 seconds into a window."""
        alerts, contacts, doubts = [], [], []
        for i, kind in enumerate(sheet):
            begin, port = i * gap + 5, LOGIN_PORT if kind == "guess" else WEB_PORT
            self.note(begin, "START", kind)
            if kind != "guess":
                self.note(begin + 40, "END", kind)
            if i not in quiet_start:
                contacts.append((begin, ATTACKER, port))
            if i in crowd:
                contacts.append((begin, PHONE, port))
            contacts.append((begin + 40, ATTACKER, port))
            number = i * gap // 30
            if i not in missed:
                alerts.append((number, ATTACKER, begin + (61 if i in late else 31)))
            if i in unreliable:
                doubts.append(number)
        self.record("attacks", 0, len(sheet) * gap // 30, alerts, contacts, doubts)

    def add_alerts(self, starts, source=None):
        """Copy the first alert in the attack recording to other windows (or another device)."""
        path = self.folder / "recordings/attacks/alerts.csv"
        first = path.read_text(encoding="utf-8").splitlines()[1].split(",")
        with open(path, "a", encoding="utf-8") as file:
            for start in starts:
                file.write(",".join([str(start), str(start + 36 * SECOND), source or first[2], *first[3:]]) + "\n")

    def normal(self, windows=360, name="normal", first=2000, **options):
        self.record(name, first, windows, **options)

    def decide(self, attacks=("attacks",), normal=("normal",)):
        out = io.StringIO()
        command = ["live_decision.py", "--attacks", *attacks, "--normal", *normal]
        with mock.patch("sys.argv", command), contextlib.redirect_stdout(out):
            code = live_decision.main()
        self.text = out.getvalue()
        self.assertEqual("RESULT: the rule is met" in self.text, code == 0)
        return code == 0

    # ------------------------------------------------------------ the rule
    def test_a_good_day_passes_and_each_kind_is_reported(self):
        self.attacks()
        self.normal()
        self.assertTrue(self.decide(), self.text)
        for line in ("Port scans: 5 of 5", "Floods: 5 of 5", "Scripted logins: 5 of 5", "15 of 15",
                     "built to match the model"):
            self.assertIn(line, self.text)

    def test_thirteen_runs_are_enough_and_twelve_are_not(self):
        self.attacks(missed=(0, 7))
        self.normal()
        self.assertTrue(self.decide(), self.text)
        self.setUp()
        self.attacks(missed=(0, 7, 12))
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("12 of 15", self.text)

    def test_an_alert_after_sixty_seconds_is_a_miss(self):
        self.attacks(late=(1, 2, 3))
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("61 seconds", self.text)

    def test_an_alert_from_an_unreliable_window_is_a_miss(self):
        self.attacks(unreliable=(4, 5, 6))
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("Port scans: 4 of 5", self.text)
        self.assertIn("Floods: 3 of 5", self.text)
        self.assertIn("unreliable", self.text)

    def test_an_unclear_attacker_is_a_miss(self):
        self.attacks(quiet_start=(0,), crowd=(5, 10))   # nobody seen, and two devices at once
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("12 of 15", self.text)
        self.assertEqual(self.text.count("unclear who attacked"), 3)

    def test_an_alert_about_another_device_does_not_help(self):
        self.attacks(missed=(0, 1, 2))
        self.add_alerts([DAY + i * GAP * SECOND for i in (0, 1, 2)], source="device-9")
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("12 of 15", self.text)

    def test_an_alert_from_before_the_attack_does_not_help(self):
        # The window that ended just before the start is scored a few seconds after the start.
        self.attacks(missed=(3, 4, 5))
        self.add_alerts([DAY + (i * GAP - 30) * SECOND for i in (3, 4, 5)])
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("12 of 15", self.text)

    def test_too_few_normal_windows(self):
        self.attacks()
        self.normal(windows=359)
        self.assertFalse(self.decide())
        self.assertIn("359", self.text)
        self.normal(windows=1, name="more", first=4000)
        self.assertTrue(self.decide(normal=("normal", "more")), self.text)

    def test_unreliable_normal_windows_do_not_count_but_their_alerts_do(self):
        self.attacks()
        far_apart = [(2000 + 10 * i, PHONE, 60_100 + 300 * i) for i in range(4)]
        self.normal(windows=361, unreliable=[2000])
        self.assertTrue(self.decide(), self.text)
        self.normal(windows=364, name="alerts", first=2000, unreliable=[a[0] for a in far_apart], alerts=far_apart)
        self.assertFalse(self.decide(normal=("alerts",)))
        self.assertIn("360 complete, reliable windows", self.text)
        self.assertIn("4 false alarms", self.text)

    def test_three_false_alarms_are_allowed_and_close_ones_are_one_alert(self):
        self.attacks()
        # Windows 2000, 2001 and 2004: no gap over 60 seconds, so the page shows one alert.
        alerts = [(n, PHONE, n * 30 + 36) for n in (2000, 2001, 2004, 2020, 2040)]
        self.normal(alerts=alerts)
        self.assertTrue(self.decide(), self.text)
        self.assertIn("3 false alarms", self.text)
        self.assertIn("5 alerting windows", self.text)

    # ------------------------------------------------------------ the run sheet
    def test_every_run_must_be_there_and_none_may_be_added(self):
        for sheet, message in ((SHEET[:-1], "4 scripted logins, not 5"), (["scan", *SHEET], "6 port scans, not 5")):
            with self.subTest(message):
                self.setUp()
                self.attacks(sheet)
                self.normal()
                self.assertFalse(self.decide())
                self.assertIn(message, self.text)

    def test_runs_too_close_together_are_a_problem(self):
        self.attacks(gap=150)     # 150 seconds between starts, about 110 of them quiet
        self.normal()
        self.assertFalse(self.decide())
        self.assertIn("less than 2 quiet minutes", self.text)

    def test_an_attack_during_normal_use_is_a_problem(self):
        self.attacks()
        self.normal(first=3)
        self.assertFalse(self.decide())
        self.assertIn("normal-use recording", self.text)

    def test_a_run_while_the_detector_was_off_is_a_miss(self):
        self.attacks()
        for name in ("connections", "windows", "alerts"):     # the detector stopped after 14 runs
            path = self.folder / f"recordings/attacks/{name}.csv"
            lines = path.read_text(encoding="utf-8").splitlines()
            keep = [x for x in lines[1:] if int(x.split(",")[0]) < DAY + 14 * GAP * SECOND]
            path.write_text("\n".join([lines[0], *keep]) + "\n", encoding="utf-8")
        self.record("later", 15 * GAP // 30, 4)               # and was started again too late
        self.normal()
        self.assertTrue(self.decide(attacks=("attacks", "later")), self.text)
        self.assertIn("14 of 15", self.text)
        self.assertIn("the detector was not recording", self.text)

    def test_the_same_recording_cannot_be_counted_twice(self):
        self.attacks()
        self.normal(windows=180)
        for names in (dict(normal=("normal", "normal")), dict(normal=("normal", "attacks")),
                      dict(attacks=("attacks", "attacks"))):
            with self.subTest(names):
                self.assertFalse(self.decide(**names))
                self.assertIn("named twice", self.text)

    def test_two_names_for_one_folder_are_the_same_recording(self):
        self.attacks()
        self.normal(windows=180)
        for other in ("NORMAL", "normal/", "./normal", "../recordings/normal"):
            with self.subTest(other):
                self.assertFalse(self.decide(normal=("normal", other)))
                self.assertIn("named twice", self.text)

    def test_a_run_that_began_before_the_normal_recording_is_a_problem(self):
        begin = 2000 * 30      # the normal recording starts here
        for kind in ("flood", "guess"):
            with self.subTest(kind):
                self.setUp()
                self.attacks()
                self.note(begin - 20, "START", kind)
                if kind == "flood":
                    self.note(begin + 20, "END", kind)
                # Guessing has no END note, so its last login shows how long it went on.
                self.normal(contacts=[(begin + 20, ATTACKER, LOGIN_PORT)] if kind == "guess" else ())
                self.assertFalse(self.decide())
                self.assertIn("normal-use recording", self.text)

    def test_a_run_that_ended_before_the_normal_recording_is_fine(self):
        self.attacks()
        self.note(2000 * 30 - 50, "START", "flood")
        self.note(2000 * 30 - 10, "END", "flood")
        self.normal()
        self.assertTrue(self.decide(), self.text)

    def test_a_run_outside_the_recordings_on_the_same_day_is_reported(self):
        self.attacks()
        self.normal()
        self.assertTrue(self.decide())
        self.assertNotIn("outside", self.text)
        self.note(-600, "START", "scan")          # ten minutes before the recording
        self.note(-3 * 86_400, "START", "scan")   # an earlier day is not part of day two
        self.assertTrue(self.decide())            # the script cannot know why, so it only asks
        self.assertIn("1 run on the same day outside these recordings", self.text)

    def test_missing_files_are_explained(self):
        with self.assertRaisesRegex(SystemExit, "no recording called"):
            self.decide()
        self.normal()
        with self.assertRaisesRegex(SystemExit, "runs.csv"):
            self.decide(attacks=("normal",))


if __name__ == "__main__":
    unittest.main()
