"""Test the dashboard through Streamlit's in-process AppTest, without a browser."""

import csv
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

import predict_csv
from model_catalog import MODELS

ROOT = Path(__file__).resolve().parents[1]


class StreamlitTests(unittest.TestCase):
    def setUp(self):
        st.cache_data.clear()
        st.cache_resource.clear()
        self.app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=300)

    def run_app(self):
        self.app.run()
        self.assertFalse(self.app.exception, [error.value for error in self.app.exception])

    def view(self, page):
        self.app.radio(key="page").set_value(page)
        self.run_app()
        self.assertEqual(self.app.title[0].value, page if page != "Overview" else "Network Intrusion Detection")

    def upload(self, data, name="traffic.csv"):
        self.app.file_uploader[0].set_value((name, data, "text/csv"))
        self.run_app()

    def test_all_views_and_demo(self):
        self.run_app()
        for page in ["Analyze CSV", "Alerts", "Attack Statistics", "Model Performance",
                     "About the Model", "Overview"]:
            self.view(page)
            self.assertFalse(self.app.error, [error.value for error in self.app.error])
        self.app.button(key="demo_overview").click()
        self.run_app()
        metrics = {card.label: card.value for card in self.app.metric}
        self.assertEqual(metrics["Analyzed records"], "7")
        self.assertEqual(metrics["Flagged Suspicious"], "4")
        self.assertEqual(metrics["Flagged share"], "57.1%")
        self.assertEqual(metrics["Normal"], "3")
        self.view("Analyze CSV")
        self.app.radio(key="row_filter").set_value("Suspicious only")
        self.run_app()
        self.assertEqual(len(self.app.dataframe[-1].value), 4)
        self.app.text_input(key="search").set_value("c02")
        self.run_app()
        self.assertEqual(list(self.app.dataframe[-1].value["connection_id"]), ["c02"])
        self.assertEqual(len(self.app.download_button), 2)
        with patch.object(st, "download_button", wraps=st.download_button) as download:
            self.view("Alerts")
        exported = download.call_args.args[1].decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(exported)))
        self.assertEqual([row["connection_id"] for row in rows], ["c02", "c04", "c06", "c07"])
        self.assertTrue(all(row["prediction"] == "Suspicious" for row in rows))

    def test_upload_removal_and_bad_replacement_clear_results(self):
        self.run_app()
        self.view("Analyze CSV")
        demo = (ROOT / "data/example_unlabeled.csv").read_bytes()
        self.upload(demo)
        self.assertEqual(len(self.app.download_button), 2)
        self.app.file_uploader[0].clear()
        self.run_app()
        self.assertFalse(self.app.download_button)
        self.assertFalse(self.app.success)
        self.assertNotIn("source", self.app.session_state)
        self.view("Alerts")
        self.assertFalse(self.app.metric)
        self.view("Analyze CSV")
        self.upload(demo)
        self.upload((ROOT / "data/example_invalid.csv").read_bytes())
        self.assertIn("data row 2", self.app.error[0].value)
        self.assertIn("bytes_sent", self.app.error[0].value.replace("\\", ""))
        self.assertFalse(self.app.download_button)
        self.upload(b"\xff")
        self.assertIn("UTF-8", self.app.error[0].value.replace("\\", ""))
        self.assertFalse(self.app.download_button)

    def test_navigation_keeps_the_current_data(self):
        self.run_app()
        self.view("Analyze CSV")
        self.upload((ROOT / "data/demo_heldout_sample.csv").read_bytes(), "sample.csv")
        self.view("Alerts")
        self.assertIn("of 400", self.app.metric[0].value)
        self.view("Analyze CSV")
        self.assertEqual(len(self.app.dataframe[-1].value), 400)
        self.app.button(key="demo_analyze").click()
        self.run_app()
        self.assertEqual(len(self.app.dataframe[-1].value), 7)

    def test_every_model_matches_the_shared_predictor(self):
        self.run_app()
        self.view("Analyze CSV")
        for entry in MODELS:
            self.app.selectbox(key="model_name").select(entry["name"])
            self.run_app()
            model = predict_csv.load_model(ROOT / entry["model_path"])
            demo = "example_extended.csv" if len(model.features) == 9 else "example_unlabeled.csv"
            for name in [demo, "demo_heldout_sample.csv"]:
                with self.subTest(model=entry["id"], file=name):
                    path = ROOT / "data" / name
                    _, _, values = predict_csv.read_input(path, model.features, model.categories)
                    expected = predict_csv.predict(model, values)
                    self.upload(path.read_bytes(), name)
                    self.assertFalse(self.app.error)
                    self.assertEqual(list(self.app.dataframe[-1].value["prediction"]), expected)
        self.upload((ROOT / "data/example_unlabeled.csv").read_bytes())
        self.assertIn("required column", self.app.error[0].value)
        self.assertFalse(self.app.download_button)
        extended = (ROOT / "data/example_extended.csv").read_bytes()
        self.upload(extended.replace(b",http,", b",misspelled,"))
        self.assertIn("service", self.app.error[0].value)
        self.assertFalse(self.app.download_button)

    def test_unavailable_model_keeps_saved_views_accessible(self):
        with patch.object(predict_csv, "load_model", side_effect=predict_csv.ModelError("missing file")):
            self.run_app()
            self.view("Analyze CSV")
            self.assertIn("model could not be loaded", self.app.error[0].value)
            self.view("Model Performance")
            self.assertFalse(self.app.error)
            self.view("Attack Statistics")
            self.assertFalse(self.app.error)

    def test_missing_examples_and_evaluation(self):
        # An isolated copy deliberately lacks data and artifacts. Leave project files alone.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "app.py"
            shutil.copyfile(ROOT / "app.py", path)
            self.app = AppTest.from_file(str(path), default_timeout=300)
            self.run_app()
            self.app.button(key="demo_overview").click()
            self.run_app()
            self.assertIn("Could not open", self.app.error[0].value)
            self.view("Model Performance")
            self.assertTrue(any("evaluation is missing" in error.value for error in self.app.error))
            evaluation = Path(folder) / "artifacts/stage6/evaluation.json"
            evaluation.parent.mkdir(parents=True)
            for text in ["{", "null", '{"heldout_results":{"dt_3":{"confusion_matrix":[]}}}']:
                evaluation.write_text(text, encoding="utf-8")
                self.run_app()
                self.assertTrue(any("evaluation is missing" in error.value for error in self.app.error))
                self.view("Overview")
                self.view("Model Performance")
            self.view("Attack Statistics")
            self.assertTrue(any("held-out predictions are unavailable" in e.value for e in self.app.error))


if __name__ == "__main__":
    unittest.main()
