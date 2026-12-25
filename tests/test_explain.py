"""Check the "Why was this flagged?" explanations against the real saved tree."""

import unittest
from unittest.mock import patch

import explain_tree
import predict_csv
import serve_dashboard as api
from test_api import HEADER, ROOT, LocalServer

EXPLAIN = "/api/explain?model=dt_3"


class ExplainTreeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = predict_csv.load_model(ROOT / predict_csv.DEFAULT_MODEL)
        _, _, cls.values = predict_csv.read_input(ROOT / "data/example_unlabeled.csv")

    def test_final_label_matches_predict_csv_for_all_seven_rows(self):
        labels = [explain_tree.explain(self.model, row)["label"] for row in self.values]
        self.assertEqual(len(labels), 7)
        self.assertEqual(labels, predict_csv.predict(self.model, self.values))

    def test_row_two_shows_the_real_path_and_leaf_counts(self):
        self.assertEqual(explain_tree.explain(self.model, self.values[1]), {
            "steps": ["bytes sent 0 is at most 28.5",
                      "bytes received 0 is at most 3.5",
                      "bytes sent 0 is at most 0.5",
                      "duration in seconds 0 is at most 22.5",
                      "duration in seconds 0 is at most 2",
                      "duration in seconds 0 is at most 0.5"],
            "label": "Suspicious",
            "training_counts": {"Normal": 3183, "Suspicious": 45449},
            "training_total": 48632,
        })

    def test_right_branches_read_more_than(self):
        steps = explain_tree.explain(self.model, self.values[6])["steps"]   # 1,032 bytes sent
        self.assertEqual(steps[0], "bytes sent 1,032 is more than 28.5")

    def test_a_value_equal_to_the_limit_goes_left(self):
        steps = explain_tree.explain(self.model, [0.5, 0.0, 0.0])["steps"]
        self.assertEqual(steps[-1], "duration in seconds 0.5 is at most 0.5")


class ExplainEndpointTests(LocalServer):
    def test_one_row_is_explained(self):
        status, result = self.request(EXPLAIN, HEADER + b"4,0,15\n")
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])
        self.assertEqual(result["label"], "Suspicious")
        self.assertEqual(result["steps"][0], "bytes sent 0 is at most 28.5")

    def test_requests_are_checked_like_predictions(self):
        with patch.object(api, "get_model") as loader:
            for path, headers, expected in [
                (EXPLAIN, {"Host": "example.invalid"}, 403),
                (EXPLAIN, {"Origin": "https://example.invalid"}, 403),
                (EXPLAIN, {"Content-Type": "application/json"}, 415),
                (EXPLAIN, {"Content-Length": "-1"}, 411),
                (EXPLAIN, {"Content-Length": str(api.MAX_UPLOAD_BYTES + 1)}, 413),
                (EXPLAIN, {"Transfer-Encoding": "chunked"}, 400),
                ("/api/explain?model=unknown", {}, 400),
                ("/api/explain", {}, 400),
            ]:
                with self.subTest(path=path, headers=headers):
                    self.assertEqual(self.request(path, b"", headers)[0], expected)
            loader.assert_not_called()

    def test_other_models_are_refused(self):
        for model_id in api.MODELS_BY_ID:
            if model_id == explain_tree.MODEL_ID:
                continue
            with self.subTest(model=model_id):
                status, result = self.request(f"/api/explain?model={model_id}", HEADER + b"0,0,0\n")
                self.assertEqual(status, 400)
                self.assertIn("only for the single decision tree", result["error"])

    def test_bad_rows_are_rejected_without_an_explanation(self):
        for data, message in [
            (b"", "empty"), (HEADER, "no data rows"), (b"\xff", "not valid UTF-8"),
            (HEADER + b"0,-5,0\n", "column 'bytes_sent'"),
            (HEADER + b"0,,0\n", "column 'bytes_sent' is empty"),
            (HEADER + b"nan,0,0\n", "column 'duration_seconds'"),
            (b"duration_seconds,bytes_sent\n0,0\n", "bytes_received"),
            (HEADER + b"0,0,0\n0,0,0\n", "exactly one"),
        ]:
            with self.subTest(message=message):
                status, result = self.request(EXPLAIN, data)
                self.assertEqual(status, 200)
                self.assertFalse(result["ok"])
                self.assertIn(message, result["error"])
                self.assertNotIn("steps", result)


if __name__ == "__main__":
    unittest.main()
