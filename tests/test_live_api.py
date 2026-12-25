"""GET /api/live/status: what the Live Monitor page is told about the detector."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import live_records
import serve_dashboard as api
from test_api import LocalServer


def now_us():
    return time.time_ns() // 1000


class LiveStatusTests(LocalServer):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "NIDS-live" / "status.json"
        self.enterContext(patch.object(live_records, "STATUS_FILE", self.file))

    def save(self, **changes):
        status = dict(running=True, error="", updated_us=now_us(), alerts=[], dropped=0)
        live_records.write_status({**status, **changes}, self.file)

    def ask(self):
        code, answer = self.request("/api/live/status")
        self.assertEqual((code, answer["ok"]), (200, True))
        return answer

    def test_running(self):
        self.save(alerts=[{"source": "192.168.43.20"}], dropped=4)
        answer = self.ask()
        self.assertTrue(answer["running"])
        self.assertEqual((answer["dropped"], len(answer["alerts"])), (4, 1))

    def test_never_started(self):
        answer = self.ask()
        self.assertEqual((answer["running"], answer["error"], answer["alerts"]), (False, "", []))

    def test_stopped_normally_keeps_its_error_and_alerts(self):
        self.save(running=False, error="The network adapter stopped responding", alerts=[{}])
        answer = self.ask()
        self.assertFalse(answer["running"])
        self.assertEqual(answer["error"], "The network adapter stopped responding")
        self.assertEqual(len(answer["alerts"]), 1)

    def test_a_file_that_stopped_changing_means_stopped(self):
        self.save(updated_us=now_us() - 3 * 1_000_000)
        self.assertTrue(self.ask()["running"])
        self.save(updated_us=now_us() - 7 * 1_000_000)
        answer = self.ask()
        self.assertFalse(answer["running"])
        self.assertIn("without closing", answer["error"])

    def test_a_damaged_file_is_never_shown_as_running(self):
        self.file.parent.mkdir()
        for text in ("", "{", "[]", "{}", '{"running": true}', "\xff",
                     '{"running": true, "updated_us": "now", "alerts": []}'):
            with self.subTest(text):
                self.file.write_text(text, encoding="latin-1")
                answer = self.ask()
                self.assertFalse(answer["running"])
                self.assertIn("could not be read", answer["error"])

    def test_the_tab_is_hidden_without_the_model(self):
        self.save()
        for path, expected in ((__file__, True), (os.path.join("no", "model.joblib"), False)):
            with patch.object(api, "LIVE_MODEL", path):
                self.assertIs(self.ask()["available"], expected)

    def test_other_websites_cannot_read_it(self):
        self.save()
        code, answer = self.request("/api/live/status", headers={"Host": "example.com"})
        self.assertEqual(code, 403)
        self.assertNotIn("alerts", json.dumps(answer))


if __name__ == "__main__":
    unittest.main()
