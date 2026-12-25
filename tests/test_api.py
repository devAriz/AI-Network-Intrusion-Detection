"""Exercise the real dashboard HTTP handler on a temporary local port."""

import csv
import functools
import http.client
import io
import json
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import closing, redirect_stderr
from pathlib import Path
from unittest.mock import Mock, patch

import predict_csv
import serve_dashboard as api

ROOT = Path(__file__).resolve().parents[1]
PREDICT = "/api/predict?model=dt_3"
HEADER = b"duration_seconds,bytes_sent,bytes_received\n"


class LocalServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Port 0 lets Windows select a free port, even with a dashboard running.
        handler = functools.partial(api.DashboardHandler, directory=api.BUILD_FOLDER)
        server = api.LocalServer((api.HOST, 0), handler)
        cls.addClassCleanup(server.server_close)
        cls.address = server.server_address
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join, 5)
        cls.addClassCleanup(server.shutdown)

    def request(self, path, body=None, headers=None, method=None):
        # The server checks the public Host value even on its temporary test port.
        fields = {"Host": f"{api.HOST}:{api.PORT}"}
        if body is not None:
            fields["Content-Type"] = "text/csv"
        fields.update(headers or {})
        with closing(http.client.HTTPConnection(*self.address, timeout=300)) as connection:
            connection.request(method or ("GET" if body is None else "POST"), path, body, fields)
            response = connection.getresponse()
            data = response.read()
            if data and response.headers.get_content_type() == "application/json":
                data = json.loads(data)
            return response.status, data


class BusyServerTests(unittest.TestCase):
    def test_many_connections_at_one_moment_all_wait_their_turn(self):
        # Nobody accepts here, as when Python is busy for a moment. A browser opens several
        # connections at once, and none of them may be refused.
        with api.LocalServer((api.HOST, 0), None) as server:
            waiting = []
            try:
                for _ in range(40):
                    waiting.append(socket.create_connection(server.server_address, 0.5))
            finally:
                for connection in waiting:
                    connection.close()


class HTTPTests(LocalServer):
    def test_second_server_on_the_same_port_is_refused(self):
        # A second copy must fail with "port in use" instead of sharing the port.
        handler = functools.partial(api.DashboardHandler, directory=api.BUILD_FOLDER)
        with self.assertRaises(OSError):
            second = api.LocalServer(self.address, handler)
            second.server_close()

    def setUp(self):
        # Keep transport and CSV checks runnable without the machine learning libraries.
        self.model = Mock(features=predict_csv.FEATURES, categories={})
        self.model.predict.side_effect = lambda rows: [
            "Suspicious" if row[1] == 0 else "Normal" for row in rows]
        loader = patch.object(api, "get_model", return_value=self.model)
        self.loader = loader.start()
        self.addCleanup(loader.stop)

    def test_health_examples_and_unknown_routes(self):
        self.assertEqual(self.address[0], "127.0.0.1")
        self.assertEqual(self.request("/api/health"), (200, {"ok": True}))
        status, examples = self.request("/api/examples")
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in examples], list(api.EXAMPLES_BY_ID))
        for item in examples:
            self.assertEqual(self.request(f"/api/examples/{item['id']}"),
                             (200, (ROOT / item["file"]).read_bytes()))
        for path in ["/api/missing", "/api/examples/missing"]:
            self.assertEqual(self.request(path)[0], 404)
        with patch.object(api, "PROJECT_FOLDER", str(ROOT / "missing-data-folder")):
            status, error = self.request("/api/examples/classroom_3")
            self.assertEqual(status, 503)
            self.assertIn("example file is unavailable", error["error"])
        self.loader.assert_not_called()

    def test_request_rejections(self):
        for path, headers, expected in [
            (PREDICT, {"Host": "example.invalid"}, 403),
            (PREDICT, {"Origin": "https://example.invalid"}, 403),
            (PREDICT, {"Content-Type": "application/x-www-form-urlencoded"}, 415),
            ("/api/predict?model=unknown", {}, 400),
            ("/api/unknown", {}, 404),
            (PREDICT, {"Content-Length": "-1"}, 411),
            (PREDICT, {"Content-Length": "unknown"}, 411),
            (PREDICT, {"Content-Length": str(api.MAX_UPLOAD_BYTES + 1)}, 413),
            (PREDICT, {"Transfer-Encoding": "chunked"}, 400),
        ]:
            with self.subTest(path=path, headers=headers):
                self.assertEqual(self.request(path, b"", headers)[0], expected)
        for path in ["/../README.md", "/%2e%2e/README.md", "/..%5cREADME.md"]:
            self.assertEqual(self.request(path)[0], 404)
            self.assertEqual(self.request(path, method="HEAD"), (404, b""))
        self.loader.assert_not_called()

    def test_input_errors_return_no_partial_result(self):
        for data, message in [
            (b"", "empty"), (HEADER, "no data rows"), (b"\xff", "not valid UTF-8"),
            (b"duration_seconds, bytes_sent \n", "bytes_received"),
            (HEADER + b'1,2,"3', "not valid CSV"), (HEADER + b"0,1\n", "2 fields"),
            ((ROOT / "data/example_invalid.csv").read_bytes(), "data row 2, column 'bytes_sent'"),
        ]:
            with self.subTest(message=message):
                status, result = self.request(PREDICT, data)
                self.assertEqual(status, 200)
                self.assertFalse(result["ok"])
                self.assertIn(message, result["error"])
                self.assertNotIn("csv", result)
                self.assertNotIn("predictions", result)
                if message == "bytes_received":
                    self.assertEqual(result["columns"], ["duration_seconds", "bytes_sent"])
        self.model.predict.assert_not_called()

    def test_line_count_and_deadline(self):
        with patch.object(api, "MAX_LINES", 2):
            for ending in (b"\n", b"\r\n", b"\r"):
                data = ending.join([HEADER.strip(), b"0,1,3", b"0,1,3"])
                self.assertEqual(api.count_lines(data), 3)
                self.assertEqual(api.count_lines(data + ending), 3)
                status, result = self.request(PREDICT, data)
                self.assertEqual(status, 200)
                self.assertIn("more than 2 lines", result["error"])
        with patch.object(api, "UPLOAD_DEADLINE_SECONDS", 0):
            self.assertEqual(self.request(PREDICT, HEADER)[0], 408)
            # Even when unread body bytes remain in Windows's socket buffer, the client
            # must receive 408 rather than a Winsock connection-abort reset.
            status, error = self.request(PREDICT, HEADER * 5000)
            self.assertEqual(status, 408)
            self.assertIn("took too long", error["error"])
        # A final read that started on time but completed too late must also fail.
        request = Mock(timeout=30)
        request.rfile.read1.return_value = b"x"
        with patch.object(api, "time") as clock:
            clock.monotonic.side_effect = [0, 59, 61]
            with self.assertRaises(TimeoutError):
                api.DashboardHandler.read_body(request, 1)
            request.connection.settimeout.assert_any_call(1)
            request.connection.settimeout.assert_called_with(30)
        self.loader.assert_not_called()

    def test_model_error_is_distinct_from_csv_error(self):
        self.loader.side_effect = predict_csv.ModelError("missing saved file")
        status, result = self.request(PREDICT, HEADER + b"0,1,2\n")
        self.assertEqual(status, 503)
        self.assertFalse(result["ok"])
        self.assertEqual(result["model"]["id"], "dt_3")
        self.assertIn("model is unavailable", result["error"])
        self.assertEqual(self.request("/api/health")[0], 200)

    def test_predictions_patterns_and_downloads(self):
        data = ('note, bytes_sent ,duration_seconds,bytes_received\r\n'
                '"a,b",0,1,3\r\n"two\nlines",5,.5,0\r\nlast,000,1.0,3').encode("utf-8-sig")
        status, result = self.request(PREDICT, data, {"Content-Type": "text/csv; charset=utf-8",
                                                     "Origin": "http://127.0.0.1:5173"})
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertEqual(result["input_columns"], [2, 1, 3])
        self.assertEqual(result["counts"], {"Normal": 1, "Suspicious": 2})
        self.assertEqual(result["shares"], {"Normal": "33.3%", "Suspicious": "66.7%"})
        self.assertEqual(result["patterns"], [0, 1, 0])
        self.assertEqual(result["predictions"], ["Suspicious", "Normal", "Suspicious"])
        rows = list(csv.reader(io.StringIO(result["csv"], newline="")))
        alerts = list(csv.reader(io.StringIO(result["alerts_csv"], newline="")))
        self.assertEqual(rows[0], [*result["header"], "prediction"])
        self.assertEqual([row[:-1] for row in rows[1:]], result["rows"])
        self.assertEqual(alerts, [rows[0], rows[1], rows[3]])
        self.assertEqual(rows[2][0], "two\nlines")

    def test_busy_server_answers_503_after_reading_the_upload(self):
        # With no free analysis slot, the whole ~1 MB body is read first, so the client
        # sees the 503 message instead of a connection reset.
        slots = Mock()
        slots.acquire.return_value = False
        body = HEADER + b"0,1,2\n" * 170_000
        self.assertGreater(len(body), 1_000_000)
        with patch.object(api, "ANALYSIS_SLOTS", slots):
            status, result = self.request(PREDICT, body)
        self.assertEqual(status, 503)
        self.assertFalse(result["ok"])
        self.assertIn("busy", result["error"])
        self.loader.assert_not_called()

    def test_duplicate_content_length_is_refused(self):
        # http.client can't send two Content-Length headers, so write the request by hand.
        raw = (f"POST {PREDICT} HTTP/1.0\r\nHost: {api.HOST}:{api.PORT}\r\n"
               "Content-Type: text/csv\r\nContent-Length: 5\r\nContent-Length: 5\r\n\r\n").encode()
        with closing(socket.create_connection(self.address, timeout=30)) as connection:
            connection.sendall(raw + b"a,b,c")
            reply = b""
            while chunk := connection.recv(4096):
                reply += chunk
        self.assertTrue(reply.startswith(b"HTTP/1.0 400"), reply[:40])
        self.assertIn(b"one Content-Length", reply)
        self.loader.assert_not_called()

    def test_unexpected_error_gives_generic_500(self):
        with patch.object(predict_csv, "predict", side_effect=RuntimeError("secret detail")), \
                redirect_stderr(io.StringIO()):     # hide the expected traceback
            status, result = self.request(PREDICT, HEADER + b"0,1,2\n")
        self.assertEqual(status, 500)
        self.assertFalse(result["ok"])
        self.assertIn("unexpected problem", result["error"])
        self.assertNotIn("secret detail", json.dumps(result))

    def test_client_disconnect_during_reply_is_quiet(self):
        sent = []

        def fail(handler, status, *args):
            sent.append(status)
            raise ConnectionResetError("tab closed")

        errors = io.StringIO()
        with patch.object(api.DashboardHandler, "send_response", fail), redirect_stderr(errors):
            try:
                self.request(PREDICT, HEADER + b"0,1,2\n")
            except (http.client.HTTPException, OSError):
                pass            # the server closed without answering, as expected
        self.assertEqual(sent, [200])          # no second attempt with a 500
        self.assertNotIn("Traceback", errors.getvalue())
        self.assertLessEqual(len(errors.getvalue().splitlines()), 1)
        # Idle timeouts call log_error -> log_message before parse_request sets command/path.
        idle_log = io.StringIO()
        bare = api.DashboardHandler.__new__(api.DashboardHandler)
        with redirect_stderr(idle_log):
            bare.log_message("Request timed out: %r", TimeoutError("idle"))
        self.assertIn("->", idle_log.getvalue())

class ModelParityTests(LocalServer):
    def test_all_four_models_match_cli_downloads(self):
        source = ROOT / "data/demo_heldout_sample.csv"
        with tempfile.TemporaryDirectory() as folder:
            for model in api.MODELS:
                with self.subTest(model=model["id"]):
                    path = Path(folder) / "predictions.csv"
                    process = subprocess.run([sys.executable, "predict_csv.py", source, path,
                                              "--model", model["model_path"]], cwd=ROOT,
                                             text=True, capture_output=True, timeout=300)
                    self.assertEqual(process.returncode, 0, process.stdout + process.stderr)
                    status, result = self.request(f"/api/predict?model={model['id']}", source.read_bytes())
                    self.assertEqual(status, 200, result.get("error"))
                    self.assertTrue(result["ok"], result.get("error"))
                    self.assertEqual(len(result["predictions"]), 400)
                    self.assertEqual(result["csv"].encode("utf-8"), path.read_bytes())
                    with path.open(encoding="utf-8", newline="") as f:
                        header, *rows = csv.reader(f)
                    expected = [header] + [row for row in rows if row[-1] == "Suspicious"]
                    self.assertEqual(list(csv.reader(io.StringIO(result["alerts_csv"]))), expected)


if __name__ == "__main__":
    unittest.main()
