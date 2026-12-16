"""Exercise both upgraded schemas using fitted toy pipelines and in-memory HTTP."""

import copy
import csv
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier

import model_catalog
import predict_csv as prediction
import serve_dashboard as api
from ml_features import CATEGORIES, COMPACT, FULL, KINDS


def record(group):
    row = dict.fromkeys(FULL, "0")
    row.update(duration_seconds=str(group), protocol_type="tcp",
               service="smtp" if group else "http", flag="SF")
    return row


def toy_bundle(model_id, features):
    # Identical first two inputs with opposite labels produce a score of exactly
    # 0.5. The saved >= threshold must win over the tree's Normal tie-break.
    records = [record(group) for group in (0, 0, 1, 1)]
    numbers = [name for name in features if name not in CATEGORIES]
    table = pd.DataFrame(records, columns=features).astype(dict.fromkeys(numbers, float))
    encode = ColumnTransformer([
        ("text", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORIES),
        ("numbers", "passthrough", numbers),
    ])
    pipeline = Pipeline([("encode", encode), ("model", DecisionTreeClassifier(random_state=42))])
    pipeline.fit(table, ["Normal", "Suspicious", "Normal", "Normal"])
    categories = {name: sorted(set(table[name])) for name in CATEGORIES}
    return {"format": "nids-ml-2", "id": model_id, "name": f"Test {model_id}",
            "estimator": pipeline, "features": features.copy(), "categories": categories,
            "threshold": 0.5}


def example(features, change=None):
    # Preserve unused columns, padding, reordered inputs and equivalent values.
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(["id", *(f" {name} " for name in reversed(features))])
    for index, group in enumerate((0, 1, 0)):
        row = record(group)
        if index == 2:
            row["duration_seconds"] = "0.0"
            row.update(change or {})
        writer.writerow([f"row,{index}", *(row[name] for name in reversed(features))])
    return stream.getvalue().encode("utf-8-sig")


def request(path, body=None):
    """Feed the real HTTP handler a request without starting a listening server."""
    method = "GET" if body is None else "POST"
    data = body or b""
    headers = (f"{method} {path} HTTP/1.0\r\nHost: {api.HOST}:{api.PORT}\r\n"
               f"Content-Type: text/csv\r\nContent-Length: {len(data)}\r\n\r\n").encode()
    connection = Mock()
    connection.makefile.return_value = io.BytesIO(headers + data)
    response = bytearray()
    connection.sendall.side_effect = response.extend
    with redirect_stderr(io.StringIO()):
        api.DashboardHandler(connection, (api.HOST, 0), Mock(), directory=api.BUILD_FOLDER)
    head, answer = bytes(response).split(b"\r\n\r\n", 1)
    status = int(head.split()[1])
    return status, json.loads(answer) if b"application/json" in head else answer


class MLInferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compact = toy_bundle("ml_compact", COMPACT)
        cls.full = toy_bundle("ml_full", FULL)

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(api, "PROJECT_FOLDER", str(self.folder)))
        self.enterContext(patch.object(api, "_loaded_models", {}))

    def save(self, model_id, bundle):
        path = self.folder / api.MODELS_BY_ID[model_id]["model_path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(bundle, path)
        return path

    def test_catalog_and_example_routes(self):
        self.assertEqual([m["id"] for m in model_catalog.MODELS], ["dt_3", "rf_3", "dt_ext", "rf_ext"])
        self.assertEqual(len(model_catalog.EXAMPLES), 4)
        self.assertEqual(len(api.MODELS_BY_ID), 6)
        source = self.folder / "data/example_ml_training.csv"
        source.parent.mkdir()
        source.write_bytes(example(FULL))
        status, examples = request("/api/examples")
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in examples], [e["id"] for e in model_catalog.EXAMPLES] + ["ml_training"])
        self.assertEqual(request("/api/examples/ml_training"), (200, source.read_bytes()))
        self.assertEqual(request("/api/examples/example_ml_training.csv")[0], 404)
        # The held-out 40-column sample is not served before the final evaluation.
        self.assertNotIn("data/example_ml.csv", [item["file"] for item in examples])
        self.assertEqual(request("/api/examples/expanded")[0], 404)

    def test_training_example_has_no_held_out_rows(self):
        # Row numbers of the original 25,195 held-out records; nslkdd-N is row N of KDDTrain+.
        root = Path(api.__file__).resolve().parent
        with open(root / "artifacts/stage3/heldout_predictions.csv", newline="") as stream:
            held_out = {int(row["row_number"]) for row in csv.DictReader(stream)}
        [entry] = model_catalog.UPGRADED_EXAMPLES
        with open(root / entry["file"], newline="", encoding="utf-8-sig") as stream:
            rows = list(csv.DictReader(stream))
        numbers = [int(row["record_id"].removeprefix("nslkdd-")) for row in rows]
        self.assertEqual(len(held_out), 25195)
        self.assertEqual((len(numbers), len(set(numbers))), (400, 400))
        self.assertEqual(held_out.intersection(numbers), set())
        self.assertEqual(list(rows[0]), ["record_id", *FULL])

    def test_cli_api_threshold_batches_and_downloads(self):
        for bundle in [self.compact, self.full]:
            model_id = bundle["id"]
            with self.subTest(model=model_id), patch.object(prediction, "PREDICTION_BATCH_SIZE", 2):
                model = self.save(model_id, bundle)
                source, output = self.folder / "data.csv", self.folder / "result.csv"
                source.write_bytes(example(FULL))
                argv = ["predict_csv.py", str(source), str(output), "--model", str(model)]
                with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()):
                    prediction.main()
                status, result = request(f"/api/predict?model={model_id}", source.read_bytes())
                self.assertEqual(status, 200)
                self.assertTrue(result["ok"])
                self.assertEqual(result["model"], {"id": model_id, "name": bundle["name"]})
                self.assertEqual(result["inputs"], bundle["features"])
                self.assertEqual(result["predictions"], ["Suspicious", "Normal", "Suspicious"])
                self.assertEqual(result["patterns"], [0, 1, 0])
                self.assertEqual(result["csv"].encode(), output.read_bytes())
                rows = list(csv.reader(io.StringIO(result["csv"])))
                alerts = list(csv.reader(io.StringIO(result["alerts_csv"])))
                self.assertEqual(alerts, [rows[0], rows[1], rows[3]])
                self.assertEqual(rows[3][1:-1], result["rows"][2][1:])

    def test_cutoff_above_tie_and_invalid_scores(self):
        model = prediction.validate_model({**self.compact, "threshold": 0.51}, "test")
        values = prediction.read_rows(io.StringIO(example(COMPACT).decode("utf-8-sig")),
                                      model.features, model.categories)[2]
        self.assertEqual(prediction.predict(model, values), ["Normal"] * 3)
        for bad in ([[0.1, 0.9]], [[1.0]] * 3, [[np.nan, np.nan]] * 3,
                    [[-1, 2]] * 3, [[0.1, 0.8]] * 3):
            with self.subTest(bad=bad), patch.object(model.estimator, "predict_proba", return_value=bad):
                with self.assertRaisesRegex(prediction.ModelError, "probabilities"):
                    prediction.predict(model, values)

    def test_invalid_metadata_and_feature_order(self):
        for change in [
            {"id": "unknown"}, {"id": "ml_full"}, {"name": " "}, {"name": None},
            {"features": COMPACT[::-1]}, {"features": COMPACT[:-1]}, {"features": FULL},
            {"categories": {}}, {"categories": {**self.compact["categories"], "service": ["ftp"]}},
            {"categories": {**self.compact["categories"], "service": ["smtp", "http"]}},
            {"format": prediction.BUNDLE_FORMAT}, {"estimator": None},
            *({"threshold": value} for value in (None, "0.5", True, -0.01, 1.01, np.inf, np.nan)),
        ]:
            with self.subTest(change=change), self.assertRaises(prediction.ModelError):
                prediction.validate_model({**self.compact, **change}, "test")

    def test_corrupt_fitted_pipeline(self):
        for problem in ("classes", "features", "encoder", "numbers", "unfitted"):
            bundle = copy.deepcopy(self.full)
            steps = bundle["estimator"].named_steps
            if problem == "classes":
                steps["model"].classes_ = np.array(["Suspicious", "Normal"])
            elif problem == "features":
                steps["encode"].feature_names_in_ = np.array(FULL[::-1])
            elif problem == "encoder":
                steps["encode"].named_transformers_["text"].feature_names_in_ = np.array(CATEGORIES[::-1])
            elif problem == "numbers":
                name, transformer, columns = steps["encode"].transformers_[1]
                steps["encode"].transformers_[1] = (name, transformer, columns[::-1])
            else:
                bundle["estimator"].set_params(model=DecisionTreeClassifier())
            with self.subTest(problem=problem), self.assertRaises(prediction.ModelError):
                prediction.validate_model(bundle, "test")

    def test_csv_ranges(self):
        rate = next(name for name in FULL if KINDS[name] == "rate")
        for field, good, bad in [
            (rate, ["0", "1", " .25 ", "1.00"], ["", "-1", "1.00000000000000001", "2", "nan", "1e-2"]),
            ("su_attempted", ["0", "1", "2"], ["3", "-1", "1.0", ""]),
            ("logged_in", ["0", "1"], ["2", "0.5"]),
            ("count", ["0", "100"], ["-1", ".5", "1e3"]),
        ]:
            for value in good:
                self.assertEqual(prediction.parse_value(value, field, 1), float(value))
            for value in bad:
                with self.subTest(field=field, value=value), self.assertRaisesRegex(
                        prediction.InputError, f"data row 3, column '{field}'"):
                    prediction.parse_value(value, field, 3)

    def test_required_columns_and_invalid_last_row_reject_entire_upload(self):
        self.save("ml_full", self.full)
        valid = example(FULL)
        for data, message in [
            (example(COMPACT), "required column"),
            (valid.replace(b"id,", b" ,", 1), "empty name"),
            (valid.replace(b"id,", b"duration_seconds,", 1), "appears 2 times"),
            (valid.replace(b"id,", b"Prediction,", 1), "already has"),
            (example(FULL, {"service": "other"}), "data row 3, column 'service'"),
            (example(FULL, {"su_attempted": "3"}), "data row 3, column 'su_attempted'"),
        ]:
            with self.subTest(message=message), patch.object(prediction, "predict") as predict:
                status, result = request("/api/predict?model=ml_full", data)
                self.assertEqual(status, 200)
                self.assertFalse(result["ok"])
                self.assertEqual(result["model"]["name"], self.full["name"])
                self.assertIn(message, result["error"])
                self.assertNotIn("predictions", result)
                self.assertNotIn("csv", result)
                predict.assert_not_called()

    def test_wrong_model_on_disk_is_unavailable_and_never_cached(self):
        self.save("ml_full", self.compact)
        status, result = request("/api/predict?model=ml_full", example(FULL))
        self.assertEqual(status, 503)
        self.assertFalse(result["ok"])
        self.assertNotIn(str(self.folder), result["error"])
        self.assertNotIn("ml_full", api._loaded_models)
        self.save("ml_full", self.full)
        self.assertTrue(request("/api/predict?model=ml_full", example(FULL))[1]["ok"])
