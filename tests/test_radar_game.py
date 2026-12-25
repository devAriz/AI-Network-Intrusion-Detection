"""'Sneak Past the AI' game engine, rate limiting, and classroom LAN isolation tests."""

import functools
import http.client
import json
import threading
import unittest
from contextlib import closing
from unittest.mock import patch

import radar_features
import radar_game
import radar_live
import serve_dashboard as api


class FakeClock:
    def __init__(self):
        self.now = 500.0

    def __call__(self):
        return self.now

    def advance(self, seconds):
        self.now += seconds


def valid_payload(**overrides):
    data = {
        "nickname": "Amina",
        **radar_game.DEFAULT_INPUTS,
    }
    data.update(overrides)
    return data


class GameValidationTests(unittest.TestCase):
    def test_nickname_rules_and_profanity_filter(self):
        self.assertEqual(radar_game.clean_nickname("  Class Helper_1  "), "Class Helper_1")
        self.assertEqual(radar_game.clean_nickname("PassMark-09"), "PassMark-09")
        self.assertEqual(radar_game.clean_nickname("HelloWorld"), "HelloWorld")
        for bad in ("", "a", "x" * 21, "___", "bad!name", "a\nb", "f*ck", "sh1t_bot",
                    "Fuuuuck99", "ass_1", "n@zi_test", 123, None):
            with self.subTest(nickname=bad), self.assertRaises(radar_game.GameInputError):
                radar_game.clean_nickname(bad)

    def test_input_ranges_and_cross_field_checks(self):
        cleaned = radar_game.validate_submission(valid_payload(duration_us=50_000))
        self.assertEqual(cleaned["duration_us"], 50_000)
        for bad in (
            valid_payload(duration_us=0),
            valid_payload(duration_us=5_000_001),
            valid_payload(duration_us=True),
            valid_payload(fwd_packets=0),
            valid_payload(fwd_packets=51),
            valid_payload(bwd_packets=-1),
            valid_payload(bwd_bytes=5_001),
            valid_payload(fwd_data_packets=2, fwd_packets=1),
            valid_payload(bwd_packets=0, bwd_bytes=10),
            valid_payload(tcp_style="unknown_scan"),
            valid_payload(extra_field=1),
        ):
            with self.subTest(payload=bad), self.assertRaises(radar_game.GameInputError):
                radar_game.validate_submission(bad)

    def test_mapping_produces_all_12_frozen_features_in_order(self):
        for style in radar_game.STYLES_BY_ID:
            cleaned = radar_game.validate_submission(valid_payload(tcp_style=style, fwd_packets=3, bwd_packets=1))
            mapped = radar_game.to_radar_features(cleaned)
            self.assertEqual(list(mapped.keys()), radar_features.FEATURES)
            self.assertTrue(all(type(v) is int and v >= 0 for v in mapped.values()))


class GameSessionAndModelTests(unittest.TestCase):
    @unittest.skipUnless(radar_live.assets_available(), "Radar model and replay omitted from student ZIP")
    def test_real_frozen_model_judges_caught_evaded_and_too_normal(self):
        session = radar_game.GameSession(rate_limiter=radar_game.RateLimiter(max_requests=20))

        # 1. Classic fast SYN probe -> caught by the frozen forest (>= 0.25)
        caught = session.submit(valid_payload(nickname="FastScanner", duration_us=90, tcp_style="syn_probe"))
        self.assertEqual((caught["outcome"], caught["predicted"], caught["made_leaderboard"]),
                         ("caught", "Suspicious", False))
        self.assertGreaterEqual(caught["score"], 0.25)

        # 2. Slow stealth SYN scan -> scan-like and slips past the frozen AI (< 0.25)
        evaded = session.submit(valid_payload(nickname="StealthOne", duration_us=50_000, tcp_style="syn_probe"))
        self.assertEqual((evaded["outcome"], evaded["predicted"], evaded["scan_like"], evaded["made_leaderboard"]),
                         ("evaded", "Normal", True, True))
        self.assertLess(evaded["score"], 0.25)
        self.assertEqual(evaded["rank"], 1)

        # 3. Normal web traffic -> not caught, but NOT scan-like -> ineligible for leaderboard
        normal = session.submit(valid_payload(
            nickname="WebBrowser", duration_us=280_000, fwd_packets=4, bwd_packets=2,
            bwd_bytes=282, fwd_data_packets=2, tcp_style="normal_web",
        ))
        self.assertEqual((normal["outcome"], normal["scan_like"], normal["made_leaderboard"]),
                         ("too_normal", False, False))

        board = session.leaderboard()
        self.assertEqual(board["counts"], {"submissions": 3, "caught": 1, "evaded": 1, "too_normal": 1})
        self.assertEqual([row["nickname"] for row in board["leaderboard"]], ["StealthOne"])

    def test_leaderboard_ranks_lowest_score_and_deduplicates_player(self):
        scores = iter([0.20, 0.05, 0.12, 0.02])
        session = radar_game.GameSession(
            score_one=lambda _: next(scores),
            rate_limiter=radar_game.RateLimiter(max_requests=20),
        )
        session.submit(valid_payload(nickname="Zara", duration_us=50_000))       # 0.20
        session.submit(valid_payload(nickname="Bilal", duration_us=50_000))      # 0.05
        session.submit(valid_payload(nickname="zara", duration_us=60_000))       # 0.12 (improves Zara)
        session.submit(valid_payload(nickname="Zara", duration_us=70_000))       # 0.02 (beats Bilal)

        board = session.leaderboard()
        self.assertEqual([(r["rank"], r["nickname"], r["score"], r["attempts"]) for r in board["leaderboard"]],
                         [(1, "Zara", 0.02, 3), (2, "Bilal", 0.05, 1)])

        cleared = session.reset()
        self.assertEqual(cleared["leaderboard"], [])
        self.assertEqual(cleared["counts"]["submissions"], 0)

    def test_per_device_rate_limiting(self):
        clock = FakeClock()
        limiter = radar_game.RateLimiter(max_requests=3, window_seconds=30, clock=clock)
        session = radar_game.GameSession(score_one=lambda _: 0.10, rate_limiter=limiter)

        for _ in range(3):
            session.submit(valid_payload(nickname="PlayerA"), client_key="192.168.1.50")
        with self.assertRaises(radar_game.RateLimitError) as ctx:
            session.submit(valid_payload(nickname="PlayerA"), client_key="192.168.1.50")
        self.assertGreaterEqual(ctx.exception.retry_after_seconds, 1)

        # A different phone on the LAN is not blocked by PlayerA's rate limit.
        other = session.submit(valid_payload(nickname="PlayerB"), client_key="192.168.1.51")
        self.assertTrue(other["ok"])

        # After the window elapses, PlayerA can submit again.
        clock.advance(31)
        again = session.submit(valid_payload(nickname="PlayerA"), client_key="192.168.1.50")
        self.assertTrue(again["ok"])


class GameHTTPAndClassroomIsolationTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.game = radar_game.GameSession(
            score_one=lambda row: 0.95 if row["Flow Duration"] < 1000 else 0.06,
            rate_limiter=radar_game.RateLimiter(max_requests=3, window_seconds=30, clock=self.clock),
        )
        # Start BOTH servers on ephemeral ports: loopback main server + restricted LAN classroom server.
        main_handler = functools.partial(api.DashboardHandler, directory=api.BUILD_FOLDER)
        self.main_server = api.LocalServer((api.HOST, 0), main_handler)
        self.addCleanup(self.main_server.server_close)
        self.main_thread = threading.Thread(target=self.main_server.serve_forever, daemon=True)
        self.main_thread.start()
        self.addCleanup(self.main_thread.join, 5)
        self.addCleanup(self.main_server.shutdown)

        lan_handler = functools.partial(api.ClassroomGameHandler, directory=api.BUILD_FOLDER)
        self.lan_server = api.LocalServer((api.HOST, 0), lan_handler)
        self.addCleanup(self.lan_server.server_close)
        self.lan_thread = threading.Thread(target=self.lan_server.serve_forever, daemon=True)
        self.lan_thread.start()
        self.addCleanup(self.lan_thread.join, 5)
        self.addCleanup(self.lan_server.shutdown)

        for target in (
            patch.object(api, "GAME", self.game),
            patch.object(api, "CLASSROOM_URL", "http://192.168.1.20:8766/play"),
        ):
            target.start()
            self.addCleanup(target.stop)

    def _request(self, address, path, body=None, headers=None, method=None, host="127.0.0.1:8765"):
        fields = {"Host": host}
        if body is not None and not isinstance(body, bytes):
            body = json.dumps(body).encode("utf-8")
            fields["Content-Type"] = "application/json"
        fields.update(headers or {})
        with closing(http.client.HTTPConnection(*address, timeout=30)) as connection:
            connection.request(method or ("GET" if body is None else "POST"), path, body, fields)
            response = connection.getresponse()
            data = response.read()
            content_type = response.getheader("Content-Type", "")
            parsed = json.loads(data) if data and "application/json" in content_type else data
            return response.status, parsed, dict(response.getheaders())

    def test_classroom_mode_is_off_by_default(self):
        # Verify the module default leaves CLASSROOM_URL unset unless --classroom is passed.
        with patch.object(api, "CLASSROOM_URL", None):
            status, payload, _ = self._request(self.main_server.server_address, "/api/game/info")
            self.assertEqual(status, 200)
            self.assertFalse(payload["classroom_mode"])
            self.assertIsNone(payload["classroom_url"])

    def test_lan_classroom_exposes_game_routes_and_blocks_all_non_game_endpoints(self):
        lan_addr = self.lan_server.server_address
        lan_host = "192.168.1.20:8766"
        lan_origin = f"http://{lan_host}"

        # Allowed game endpoints work over the LAN host header.
        status, info, _ = self._request(lan_addr, "/api/game/info", host=lan_host)
        self.assertEqual(status, 200)
        self.assertTrue(info["classroom_mode"])

        status, board, _ = self._request(lan_addr, "/api/game/leaderboard", host=lan_host)
        self.assertEqual(status, 200)
        self.assertEqual(board["leaderboard"], [])

        status, reply, _ = self._request(
            lan_addr, "/api/game/submit",
            body=valid_payload(nickname="LanPlayer", duration_us=50_000),
            headers={"Origin": lan_origin},
            host=lan_host,
        )
        self.assertEqual(status, 200)
        self.assertEqual(reply["outcome"], "evaded")

        # Non-game endpoints MUST be unreachable from the LAN classroom server.
        blocked_gets = [
            "/api/health",
            "/api/examples",
            "/api/examples/classroom_3",
            "/api/radar/info",
            "/api/radar/state",
            "/api/radar/state?after=0",
            "/api/live/status",
            "/api/predict",
            "/overview",
            "/../README.md",
            "/%2e%2e/README.md",
            "/..%5cREADME.md",
        ]
        for path in blocked_gets:
            with self.subTest(method="GET", path=path):
                code, _, _ = self._request(lan_addr, path, host=lan_host)
                self.assertEqual(code, 404)

        blocked_posts = [
            ("/api/predict?model=dt_3", b"duration,bytes_sent,bytes_received\n1,2,3\n",
             {"Content-Type": "text/csv", "Origin": lan_origin}),
            ("/api/radar/control", {"action": "start"}, {"Origin": lan_origin}),
            ("/api/game/reset", {}, {"Origin": lan_origin}),
        ]
        for path, body, hdrs in blocked_posts:
            with self.subTest(method="POST", path=path):
                code, _, _ = self._request(lan_addr, path, body=body, headers=hdrs, host=lan_host)
                self.assertEqual(code, 404)

    def test_lan_refuses_file_uploads_bad_origin_oversized_and_enforces_rate_limit(self):
        lan_addr = self.lan_server.server_address
        lan_host = "192.168.1.20:8766"
        lan_origin = f"http://{lan_host}"

        # File upload / wrong content-type rejected with 415.
        code, _, _ = self._request(
            lan_addr, "/api/game/submit",
            body=b"duration,bytes_sent,bytes_received\n1,2,3\n",
            headers={"Content-Type": "text/csv", "Origin": lan_origin},
            host=lan_host,
        )
        self.assertEqual(code, 415)

        # Oversized body rejected with 413.
        code, _, _ = self._request(
            lan_addr, "/api/game/submit",
            body=b"x" * (api.MAX_JSON_BYTES + 1),
            headers={"Content-Type": "application/json", "Origin": lan_origin},
            host=lan_host,
        )
        self.assertEqual(code, 413)

        # Cross-origin POST rejected with 403.
        code, _, _ = self._request(
            lan_addr, "/api/game/submit",
            body=valid_payload(nickname="CrossSite"),
            headers={"Origin": "https://evil.example"},
            host=lan_host,
        )
        self.assertEqual(code, 403)

        # Rate limit (max 3 per 30 s) triggers 429 with Retry-After header.
        for i in range(3):
            code, _, _ = self._request(
                lan_addr, "/api/game/submit",
                body=valid_payload(nickname=f"User{i}", duration_us=50_000),
                headers={"Origin": lan_origin},
                host=lan_host,
            )
            self.assertEqual(code, 200)
        code, payload, headers = self._request(
            lan_addr, "/api/game/submit",
            body=valid_payload(nickname="User3", duration_us=50_000),
            headers={"Origin": lan_origin},
            host=lan_host,
        )
        self.assertEqual(code, 429)
        self.assertIn("Retry-After", headers)
        self.assertGreaterEqual(payload["retry_after_seconds"], 1)

    def test_loopback_keeps_host_checks_and_allows_presenter_reset(self):
        main_addr = self.main_server.server_address
        # Main server STILL rejects LAN Host headers (stays loopback-only).
        code, _, _ = self._request(main_addr, "/api/health", host="192.168.1.20:8765")
        self.assertEqual(code, 403)
        code, _, _ = self._request(main_addr, "/api/game/reset", body={}, host="192.168.1.20:8765")
        self.assertEqual(code, 403)

        # Presenter on loopback CAN reset the leaderboard.
        self._request(main_addr, "/api/game/submit", body=valid_payload(nickname="HostTest", duration_us=50_000))
        code, board, _ = self._request(main_addr, "/api/game/reset", body={})
        self.assertEqual(code, 200)
        self.assertEqual(board["leaderboard"], [])

    def test_unavailable_radar_model_returns_503_on_game_submit(self):
        broken_game = radar_game.GameSession(
            score_one=lambda _: (_ for _ in ()).throw(radar_live.RadarUnavailable("model missing"))
        )
        with patch.object(api, "GAME", broken_game), patch("sys.stderr"):
            code, payload, _ = self._request(
                self.main_server.server_address, "/api/game/submit",
                body=valid_payload(nickname="Check503"),
            )
        self.assertEqual(code, 503)
        self.assertFalse(payload["ok"])


if __name__ == "__main__":
    unittest.main()
