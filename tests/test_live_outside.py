"""The outside test must count exactly as training does, however the file is cut into pieces."""

import io
import unittest

import numpy as np
import pandas as pd

import live_outside_test as outside
from live_features import FEATURES
from live_train import COLUMNS, label_windows, prepare


class ManyPorts:
    """A stand-in model: suspicious if more than 5 ports were tried."""
    def predict_proba(self, table):
        score = (table["ports"] > 5).to_numpy(float)
        return np.column_stack([1 - score, score])


def day():
    """One hour of made-up traffic: a scan, an attack with one port, and normal rows."""
    random, rows = np.random.default_rng(3), []
    def add(src, dst, port, second, label):
        rows.append([src, dst, port, 6, pd.Timestamp("2018-02-14 12:00") + pd.Timedelta(seconds=second),
                     250_000, label, 10, 20])
    for i in range(600):
        add(f"10.0.0.{random.integers(1, 30)}", f"10.0.1.{random.integers(1, 9)}", 443, int(random.integers(3600)), "BENIGN")
    for i in range(40):
        add("10.9.9.9", "10.0.1.1", 100 + i, 600 + i / 4, "Scan")
        add("10.9.9.8", "10.0.1.1", 80, 900 + i / 4, "Bot")
        add("10.0.0.2", "10.0.1.2", 100 + i, 1200 + i / 4, "BENIGN")      # looks like a scan
        add("10.9.9.7", "10.0.1.1", 100 + i, 1500 + i / 4, "Scan - Attempted")
    names = ["Src IP", "Dst IP", "Dst Port", "Protocol", "Timestamp", "Flow Duration", "Label",
             "Total Length of Fwd Packet", "Total Length of Bwd Packet"]
    return pd.DataFrame(rows, columns=names).sample(frac=1, random_state=1)


class OutsideTests(unittest.TestCase):
    def setUp(self):
        self.csv = day().to_csv(index=False)

    def test_pieces_give_the_same_windows_as_the_whole_day(self):
        whole, _ = label_windows(prepare(pd.read_csv(io.StringIO(self.csv), usecols=list(COLUMNS))))
        parts = [label_windows(part)[0] for part in outside.read_in_parts(io.StringIO(self.csv), 70)]
        self.assertGreater(len(parts), 3)
        def numbers(table):
            columns = FEATURES + ["attack"]
            return table.reset_index()[["window", *columns]].sort_values(["window", *columns]).round(4).to_numpy()
        np.testing.assert_allclose(numbers(pd.concat(parts)), numbers(whole), atol=1e-3)

    def test_counts_by_attack_type(self):
        models = {"live_v1": dict(model=ManyPorts(), features=FEATURES, threshold=0.3)}
        result = outside.score_day(models, io.StringIO(self.csv), 70)
        self.assertEqual(result["attacks"], {"Bot": 1, "Scan": 1})
        self.assertEqual(result["models"]["live_v1"]["caught"], {"Bot": 0, "Scan": 1})
        self.assertEqual(result["models"]["live_v1"]["false_alarms"], 1)


if __name__ == "__main__":
    unittest.main()
