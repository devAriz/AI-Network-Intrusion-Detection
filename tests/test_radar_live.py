"""Attack Radar replay engine: timing, controls, counters, bursts and the HTTP routes.

Most tests use a fake clock and a fake scorer, so they run instantly. One test plays the
real replay_stream.csv through the real frozen model and checks the totals against
artifacts/radar_v1/replay.json (949 scans flagged, 0 false alarms in this clip).
"""

import functools
import http.client
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import MagicMock, patch

import radar_live
import serve_dashboard as api

ROOT = Path(__file__).resolve().parents[1]


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def row(offset_ms, value, truth):
    # "value" stands in for the 12 inputs; the fake scorer below turns it into a score.
    return {"offset_ms": offset_ms, "features": {"x": value}, "truth": truth,
            "attack_type": "Portscan" if truth == "Suspicious" else "BENIGN"}


def fake_scores(feature_rows):
    return [feature["x"] / 100 for feature in feature_rows]


ROWS = [
    row(0, 10, "Normal"),          # correct normal (score 0.10)
    row(500, 90, "Suspicious"),    # caught (0.90)
    row(1000, 25, "Normal"),       # false alarm: exactly the threshold counts as an alert
    row(1000, 5, "Suspicious"),    # missed (0.05); same time as the row before
    row(4000, 60, "Suspicious"),   # caught
]


class ReplayPlayerTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.bursts = []
        self.player = radar_live.ReplayPlayer(ROWS, fake_scores, 0.25, clock=self.clock,
                                              on_burst=self.bursts.append)

    def test_nothing_plays_before_start_and_time_follows_the_clock(self):
        self.clock.advance(60)
        state = self.player.snapshot()
        self.assertEqual((state["status"], state["clock_ms"], state["events"]), ("ready", 0, []))
        self.player.start()
        self.assertEqual(len(self.player.snapshot()["events"]), 1)     # offset 0 is due at once
        self.clock.advance(0.5)
        self.assertEqual(len(self.player.snapshot()["events"]), 2)
        self.clock.advance(0.499)
        self.assertEqual(len(self.player.snapshot()["events"]), 2)
        self.clock.advance(0.001)
        # Two rows share offset 1000 ms; both arrive together, in file order.
        state = self.player.snapshot()
        self.assertEqual([event["offset_ms"] for event in state["events"]], [0, 500, 1000, 1000])
        self.assertEqual([event["seq"] for event in state["events"]], [0, 1, 2, 3])

    def test_each_event_has_inputs_score_decision_truth_and_outcome(self):
        self.player.start()
        self.clock.advance(10)
        state = self.player.snapshot()
        self.assertEqual(state["status"], "finished")
        self.assertEqual([event["outcome"] for event in state["events"]],
                         ["correct_normal", "caught", "false_alarm", "missed", "caught"])
        third = state["events"][2]
        self.assertEqual(third["features"], {"x": 25})
        self.assertEqual((third["score"], third["predicted"], third["truth"]), (0.25, "Suspicious", "Normal"))
        self.assertEqual(state["counts"], {"processed": 5, "caught": 2, "missed": 1,
                                           "false_alarms": 1, "correct_normal": 1})
        self.assertEqual(state["clock_ms"], 4000)

    def test_polling_cursor_returns_only_new_events(self):
        self.player.start()
        self.clock.advance(1)
        first = self.player.snapshot(0)
        self.assertEqual(first["next"], 4)
        self.clock.advance(5)
        second = self.player.snapshot(first["next"])
        self.assertEqual([event["seq"] for event in second["events"]], [4])
        self.assertEqual(self.player.snapshot(99)["events"], [])     # a cursor past the end is safe

    def test_long_answers_are_split(self):
        rows = [row(i, 50, "Suspicious") for i in range(1200)]
        player = radar_live.ReplayPlayer(rows, fake_scores, 0.25, clock=self.clock)
        player.start()
        self.clock.advance(5)
        first = player.snapshot(0)
        self.assertEqual((len(first["events"]), first["next"], first["more"]),
                         (radar_live.MAX_EVENTS_PER_ANSWER, radar_live.MAX_EVENTS_PER_ANSWER, True))
        last = player.snapshot(1000)
        self.assertEqual((len(last["events"]), last["more"]), (200, False))

    def test_pause_freezes_time_and_resume_continues(self):
        self.player.start()
        self.clock.advance(0.6)
        paused = self.player.pause()
        self.assertEqual((paused["status"], paused["clock_ms"]), ("paused", 600))
        self.assertNotIn("events", paused)          # control answers never move the cursor
        self.clock.advance(100)
        state = self.player.snapshot()
        self.assertEqual((state["clock_ms"], len(state["events"])), (600, 2))
        self.player.start()
        self.clock.advance(0.4)
        self.assertEqual(self.player.snapshot()["clock_ms"], 1000)

    def test_speed_multiplies_replay_time_and_can_change_while_playing(self):
        self.player.start(speed=5)
        self.clock.advance(0.2)                      # 0.2 s x 5 = 1000 ms of replay
        self.assertEqual(self.player.snapshot()["clock_ms"], 1000)
        self.player.set_speed(2)
        self.clock.advance(0.5)                      # + 0.5 s x 2 = 2000 ms
        state = self.player.snapshot()
        self.assertEqual((state["speed"], state["clock_ms"]), (2, 2000))
        for bad in (0, 3, 10, "2", None):
            with self.subTest(speed=bad), self.assertRaises(ValueError):
                self.player.set_speed(bad)

    def test_reset_clears_everything_and_counts_a_new_run(self):
        self.player.start(speed=5)
        self.clock.advance(2)
        run = self.player.snapshot()["run"]
        state = self.player.reset()
        self.assertEqual((state["status"], state["clock_ms"], state["speed"], state["run"]),
                         ("ready", 0, 1, run + 1))
        self.assertEqual(state["counts"]["processed"], 0)
        self.assertEqual(self.player.snapshot()["events"], [])

    def test_start_after_the_end_plays_again(self):
        self.player.start()
        self.clock.advance(10)
        self.assertEqual(self.player.snapshot()["status"], "finished")
        state = self.player.start()
        self.assertEqual((state["status"], state["clock_ms"], state["counts"]["processed"]),
                         ("playing", 0, 0))

    def test_one_burst_per_run_with_its_replay_time(self):
        rows = [row(100 * i, 90, "Suspicious") for i in range(30)]
        player = radar_live.ReplayPlayer(rows, fake_scores, 0.25, clock=self.clock,
                                         on_burst=self.bursts.append)
        player.start()
        self.clock.advance(0.85)                     # alerts at 0..800 ms: 9, not yet a burst
        self.assertIsNone(player.snapshot()["burst"])
        self.clock.advance(0.05)                     # the 10th alert at 900 ms
        burst = player.snapshot()["burst"]
        self.assertEqual((burst["offset_ms"], burst["alerts"]), (900, radar_live.BURST_ALERTS))
        self.clock.advance(10)
        player.snapshot()
        self.assertEqual(len(self.bursts), 1)        # the rest of the run adds no second burst
        player.reset()
        player.start()
        self.clock.advance(10)
        player.snapshot()
        self.assertEqual(len(self.bursts), 2)        # a new run may report again

    def test_alerts_spread_out_in_time_are_not_a_burst(self):
        rows = [row(1000 * i, 90, "Suspicious") for i in range(30)]   # one alert per second
        player = radar_live.ReplayPlayer(rows, fake_scores, 0.25, clock=self.clock,
                                         on_burst=self.bursts.append)
        player.start()
        self.clock.advance(60)
        self.assertIsNone(player.snapshot()["burst"])
        self.assertEqual(self.bursts, [])

    def test_a_failing_burst_callback_does_not_break_the_replay(self):
        rows = [row(0, 90, "Suspicious")] * 12
        player = radar_live.ReplayPlayer(rows, fake_scores, 0.25, clock=self.clock,
                                         on_burst=lambda burst: 1 / 0)
        player.start()
        with patch("builtins.print"):
            state = player.snapshot()
        self.assertEqual(state["counts"]["caught"], 12)


class PredictionFreezeTests(unittest.TestCase):
    def setUp(self):
        import radar_train
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(radar_live, "_model", None))
        self.enterContext(patch.multiple(
            radar_train, BUNDLE=folder / "model", FREEZE=folder / "freeze.json",
            DEVELOPMENT=folder / "development", REPORT=folder / "report",
        ))
        for path in (radar_train.BUNDLE, radar_train.DEVELOPMENT, radar_train.REPORT):
            path.write_bytes(b"fixture")
        features = radar_train.FEATURES
        model = MagicMock(classes_=[0, 1], feature_names_in_=features)
        bundle = dict(features=features, positive_class=1, threshold=0.25)
        lock = dict(radar_train.inputs(), **bundle, model_sha256=radar_train.sha256(radar_train.BUNDLE))
        lock["versions"]["python"] = "3.12.10"
        radar_train.FREEZE.write_text(json.dumps(lock), encoding="utf-8")
        self.load = self.enterContext(patch("joblib.load", return_value=dict(bundle, model=model)))
        self.version = self.enterContext(patch("platform.python_version", return_value="3.12.14"))
        self.path = radar_train.BUNDLE

    def test_different_python_patch_loads(self):
        self.assertEqual(radar_live.load_model().threshold, 0.25)
        self.load.assert_called_once_with(self.path)

    def test_other_python_minor_fails_before_load(self):
        self.version.return_value = "3.13.0"
        with self.assertRaisesRegex(radar_live.RadarUnavailable, "Python 3.12"):
            radar_live.load_model()
        self.load.assert_not_called()

    def test_changed_library_fails_before_load(self):
        with patch("sklearn.__version__", "changed"), self.assertRaisesRegex(
                radar_live.RadarUnavailable, "Freeze mismatch: versions"):
            radar_live.load_model()
        self.load.assert_not_called()

    def test_changed_model_fails_before_load(self):
        self.path.write_bytes(b"changed")
        with self.assertRaisesRegex(radar_live.RadarUnavailable, "Changed features or model"):
            radar_live.load_model()
        self.load.assert_not_called()


requires_radar = unittest.skipUnless(radar_live.assets_available(), "Radar model and replay omitted from student ZIP")


class ReplayFileTests(unittest.TestCase):
    @requires_radar
    def test_replay_file_is_checked_against_replay_json(self):
        rows, info = radar_live.load_replay_rows()
        self.assertEqual(len(rows), info["rows"])
        self.assertEqual(rows[-1]["offset_ms"], info["duration_ms"])
        self.assertEqual(sum(r["truth"] == "Suspicious" for r in rows), info["portscan"])
        # The answer columns stay out of the model's inputs.
        for name in radar_live.NOT_INPUTS:
            self.assertNotIn(name, rows[0]["features"])
        with tempfile.TemporaryDirectory() as folder:
            changed = Path(folder) / "replay_stream.csv"
            text = radar_live.REPLAY_CSV.read_text(encoding="utf-8")
            changed.write_text(text.replace("\n1340,86931,", "\n1340,86932,", 1), encoding="utf-8")
            with self.assertRaisesRegex(radar_live.RadarUnavailable, "checksum"):
                radar_live.load_replay_rows(changed)

    @requires_radar
    def test_real_replay_matches_the_saved_clip_check(self):
        # The real frozen forest, threshold 0.25, every flow of the replay in time order.
        model = radar_live.load_model()
        self.assertEqual(model.threshold, 0.25)
        rows, info = radar_live.load_replay_rows(features=model.features)
        seen = []

        def score(feature_rows):
            seen.extend(feature_rows)
            return model.score(feature_rows)

        clock = FakeClock()
        player = radar_live.ReplayPlayer(rows, score, model.threshold, clock=clock)
        player.start(speed=5)
        clock.advance(info["duration_ms"] / 1000 / 5 + 1)
        state = player.snapshot()
        self.assertEqual(state["status"], "finished")
        self.assertTrue(all(list(features) == model.features for features in seen))
        counts = state["counts"]
        self.assertEqual(counts["processed"], info["rows"])
        self.assertEqual(counts["caught"], info["detected"])                     # 949
        self.assertEqual(counts["false_alarms"], info["false_alarms"])           # 0
        self.assertEqual(counts["missed"], info["portscan"] - info["detected"])  # 293
        self.assertEqual(counts["correct_normal"], info["normal"])               # 1,041
        # A burst is found, during the scan period of the clip.
        self.assertIsNotNone(state["burst"])
        self.assertGreaterEqual(state["burst"]["offset_ms"], info["first_scan_ms"])

    @requires_radar
    def test_summary_reports_the_saved_friday_result(self):
        service = radar_live.RadarService()
        info = service.info()
        self.assertEqual((info["rows"], info["threshold"], info["speeds"]), (2283, 0.25, [1, 2, 5]))
        self.assertEqual((info["test_results"]["caught"], info["test_results"]["scans"],
                          info["test_results"]["false_alarms"]), (4473, 6214, 47))
        self.assertIn("Port scans only", info["scope"])

    def test_load_model_retries_after_a_transient_failure(self):
        fake_bundle = {"model": object(), "features": ["Flow Duration"], "threshold": 0.25}
        verify = MagicMock(side_effect=[OSError("blocked DLL on first load"), fake_bundle])
        with patch.object(radar_live, "_model", None), patch.object(radar_live, "_verify_for_prediction", verify):
            with self.assertRaisesRegex(radar_live.RadarUnavailable, "OSError"):
                radar_live.load_model()
            model = radar_live.load_model()
            self.assertEqual((model.threshold, model.features), (0.25, ["Flow Duration"]))
            # Once loaded, subsequent calls reuse the verified model without reloading.
            self.assertIs(radar_live.load_model(), model)
            self.assertEqual(verify.call_count, 2)

    @requires_radar
    def test_load_model_works_from_another_working_directory(self):
        # Load radar_live directly by path from a temporary CWD so ROOT is not on sys.path.
        code = (
            "import importlib.util, pathlib\n"
            f"spec = importlib.util.spec_from_file_location('radar_live', {str(ROOT / 'radar_live.py')!r})\n"
            "mod = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(mod)\n"
            "model = mod.load_model()\n"
            "assert model.threshold == 0.25 and len(model.features) == 12\n"
        )
        with tempfile.TemporaryDirectory() as folder:
            result = subprocess.run([sys.executable, "-I", "-c", code], cwd=folder,
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)


class FakeService:
    """Stands in for radar_live.RadarService in HTTP tests, with a fake clock."""

    def __init__(self):
        self.clock = FakeClock()
        self._player = radar_live.ReplayPlayer(ROWS, fake_scores, 0.25, clock=self.clock)

    def info(self):
        return {"ok": True, "rows": len(ROWS)}

    def player(self):
        return self._player


class RadarHTTPTests(unittest.TestCase):
    def setUp(self):
        handler = functools.partial(api.DashboardHandler, directory=api.BUILD_FOLDER)
        server = api.LocalServer((api.HOST, 0), handler)
        self.addCleanup(server.server_close)
        self.address = server.server_address
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 5)
        self.addCleanup(server.shutdown)
        self.service = FakeService()
        swap = patch.object(api, "RADAR", self.service)
        swap.start()
        self.addCleanup(swap.stop)

    def request(self, path, body=None, headers=None, method=None):
        fields = {"Host": f"{api.HOST}:{api.PORT}"}
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode()
            fields["Content-Type"] = "application/json"
        fields.update(headers or {})
        with closing(http.client.HTTPConnection(*self.address, timeout=30)) as connection:
            connection.request(method or ("GET" if body is None else "POST"), path, body, fields)
            response = connection.getresponse()
            data = response.read()
            return response.status, json.loads(data) if data else None

    def test_controls_and_polling(self):
        self.assertEqual(self.request("/api/radar/info"), (200, {"ok": True, "rows": 5}))
        status, state = self.request("/api/radar/control", {"action": "start", "speed": 2})
        self.assertEqual((status, state["status"], state["speed"]), (200, "playing", 2))
        self.service.clock.advance(0.5)              # 1000 ms of replay at 2x
        status, state = self.request("/api/radar/state?after=0")
        self.assertEqual((status, len(state["events"]), state["next"]), (200, 4, 4))
        status, state = self.request("/api/radar/state?after=4")
        self.assertEqual(state["events"], [])
        self.assertEqual(self.request("/api/radar/control", {"action": "pause"})[1]["status"], "paused")
        self.assertEqual(self.request("/api/radar/control", {"action": "speed", "speed": 5})[1]["speed"], 5)
        self.assertEqual(self.request("/api/radar/control", {"action": "reset"})[1]["status"], "ready")

    def test_bad_requests_are_refused(self):
        for path, body, headers, expected in [
            ("/api/radar/control", {"action": "explode"}, {}, 400),
            ("/api/radar/control", {"action": "start", "speed": 3}, {}, 400),
            ("/api/radar/control", {"action": "start", "speed": True}, {}, 400),
            ("/api/radar/control", {"action": "speed"}, {}, 400),
            ("/api/radar/control", b"[1, 2]", {"Content-Type": "application/json"}, 400),
            ("/api/radar/control", b"{not json", {"Content-Type": "application/json"}, 400),
            ("/api/radar/control", b"action=start", {"Content-Type": "application/x-www-form-urlencoded"}, 415),
            ("/api/radar/control", b"x" * (api.MAX_JSON_BYTES + 1), {"Content-Type": "application/json"}, 413),
            ("/api/radar/control", {"action": "start"}, {"Origin": "https://example.invalid"}, 403),
            ("/api/radar/control", {"action": "start"}, {"Host": "192.168.1.20:8765"}, 403),
            ("/api/radar/missing", {"action": "start"}, {}, 404),
        ]:
            with self.subTest(body=body, headers=headers):
                self.assertEqual(self.request(path, body, headers)[0], expected)
        for path, headers, expected in [
            ("/api/radar/state?after=-1", {}, 400),
            ("/api/radar/state?after=abc", {}, 400),
            ("/api/radar/state", {"Host": "evil.example:8765"}, 403),
            ("/api/radar/nothing", {}, 404),
        ]:
            with self.subTest(path=path, headers=headers):
                self.assertEqual(self.request(path, headers=headers)[0], expected)
        self.assertEqual(self.service.player().snapshot()["status"], "ready")   # nothing started

    def test_an_unavailable_radar_answers_503_and_the_rest_still_works(self):
        class Broken:
            def info(self):
                raise radar_live.RadarUnavailable("model missing")
            player = info
        with patch.object(api, "RADAR", Broken()), patch("sys.stderr"):
            self.assertEqual(self.request("/api/radar/info")[0], 503)
            self.assertEqual(self.request("/api/radar/control", {"action": "start"})[0], 503)
        self.assertEqual(self.request("/api/health"), (200, {"ok": True}))


if __name__ == "__main__":
    unittest.main()
