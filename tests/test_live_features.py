"""The live model's seven numbers, the 30-second windows and the attack labels."""

import unittest

import pandas as pd

import live_features
from live_features import FEATURES, WINDOW_US, window_table
from live_train import SETTINGS, THRESHOLD, label_windows, prepare


def flow(end_us, port=80, sent=0, received=0, seconds=0.0, src="a", dst="b"):
    return dict(src=src, dst=dst, port=port, end_us=end_us, sent=sent,
                received=received, seconds=seconds)


def dataset_row(label="BENIGN", start="2017-07-07 12:00:00.000000", duration=0, protocol=6,
                src="a", port=80):
    return {"Src IP": src, "Dst IP": "b", "Dst Port": port, "Protocol": protocol,
            "Timestamp": start, "Flow Duration": duration, "Label": label,
            "Total Length of Fwd Packet": 10, "Total Length of Bwd Packet": 0}


class FeatureTests(unittest.TestCase):
    def test_the_file_does_not_claim_live_rows_equal_dataset_rows(self):
        self.assertNotIn("exactly the same", live_features.__doc__)
        self.assertIn("only approximately", live_features.__doc__)

    def test_seven_numbers_worked_out_by_hand(self):
        table = window_table(pd.DataFrame([
            flow(1, port=80, sent=100, received=0, seconds=1),
            flow(2, port=80, sent=200, received=50, seconds=2),
            flow(3, port=22, sent=0, received=0, seconds=3),
            flow(4, port=443, sent=100, received=150, seconds=6),
        ]))
        self.assertEqual(table.loc[("a", "b", 0)].to_dict(), {
            "connections": 4, "ports": 3, "same_port": 2, "no_reply_share": 0.5,
            "avg_sent": 100, "avg_received": 50, "avg_seconds": 3})

    def test_three_extra_numbers_worked_out_by_hand(self):
        flows = pd.DataFrame([
            flow(1, port=80, sent=100, received=0), flow(2, port=80, sent=100, received=50),
            flow(3, port=22, sent=0, received=0), flow(4, port=443, sent=7, received=150),
            flow(5, port=9, sent=3, src="c")])
        table = window_table(flows, FEATURES + live_features.EXTRA)
        self.assertEqual(table.loc[("a", "b", 0), live_features.EXTRA].to_dict(), {
            "same_size_share": 0.5, "empty_share": 0.25, "ports_per_connection": 0.75})
        self.assertEqual(table.loc[("c", "b", 0), live_features.EXTRA].to_dict(), {
            "same_size_share": 1, "empty_share": 0, "ports_per_connection": 1})
        # The detector asks for the seven numbers only, and they do not change.
        pd.testing.assert_frame_equal(table[FEATURES], window_table(flows))

    def test_a_connection_counts_in_the_window_where_it_ended(self):
        table = window_table(pd.DataFrame([flow(WINDOW_US - 1), flow(WINDOW_US)]))
        self.assertEqual([key[2] for key in table.index], [0, 1])

    def test_each_direction_and_device_pair_is_separate(self):
        table = window_table(pd.DataFrame([
            flow(1), flow(1, src="b", dst="a"), flow(1, src="c")]))
        self.assertEqual(table["connections"].tolist(), [1, 1, 1])

    def test_addresses_are_never_model_inputs(self):
        self.assertEqual(FEATURES, ["connections", "ports", "same_port", "no_reply_share",
                                    "avg_sent", "avg_received", "avg_seconds"])
        rows = [flow(1, port=p, src=s) for s in ("10.0.0.1", "8.8.8.8") for p in (1, 2)]
        table = window_table(pd.DataFrame(rows))
        self.assertEqual(table.iloc[0].tolist(), table.iloc[1].tolist())


class LabelTests(unittest.TestCase):
    def test_duration_is_microseconds_and_moves_the_window(self):
        flows = prepare(pd.DataFrame([
            dataset_row(duration=29_999_999), dataset_row(duration=30_000_000)]))
        first, second = flows["end_us"] // WINDOW_US
        self.assertEqual(second - first, 1)
        self.assertEqual(flows["seconds"].tolist(), [29.999999, 30.0])

    def test_only_tcp_and_udp_are_kept(self):
        rows = [dataset_row(protocol=p) for p in (0, 1, 6, 17)]
        self.assertEqual(prepare(pd.DataFrame(rows))["protocol"].tolist(), [6, 17])

    def test_attempted_only_windows_are_dropped_and_mixed_ones_are_attacks(self):
        table, types = label_windows(prepare(pd.DataFrame([
            dataset_row(src="normal"),
            dataset_row(src="attempted"), dataset_row("DoS - Attempted", src="attempted"),
            dataset_row("DoS - Attempted", src="mixed"), dataset_row("DoS", src="mixed"),
            dataset_row("DoS", src="attack"), dataset_row("DoS", src="attack"),
        ])))
        self.assertEqual({key[0]: row for key, row in table["attack"].items()},
                         {"normal": 0, "mixed": 1, "attack": 1})
        self.assertEqual(sorted(types["src"]), ["attack", "mixed"])

    def test_agreed_settings(self):
        self.assertEqual(SETTINGS, dict(n_estimators=60, max_depth=12, min_samples_leaf=3,
                                        random_state=42))
        self.assertEqual(THRESHOLD, 0.30)


if __name__ == "__main__":
    unittest.main()
