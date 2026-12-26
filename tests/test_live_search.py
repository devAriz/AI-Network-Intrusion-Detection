"""The model search: no leaks between halves, no Friday, and the winning rule as written."""

import unittest

import numpy as np
import pandas as pd

import live_search as search
from live_features import EXTRA, FEATURES


def attacks(*items):
    """(label, first window, last window) -> one attack row per window."""
    return pd.DataFrame([dict(src="a", dst="b", window=w, label=label)
                         for label, first, last in items for w in range(first, last + 1)])


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.types = attacks(("DoS Hulk", 100, 139), ("Infiltration - Portscan", 300, 399), ("Infiltration", 350, 420))
        self.windows = pd.Series(np.repeat(np.arange(1000), 3))   # three device pairs each
        self.half = search.cut(self.windows, self.types)

    def test_a_window_is_never_in_both_halves(self):
        self.assertEqual(self.half.groupby(self.windows).nunique().max(), 1)

    def test_borders_have_a_gap_of_two_windows(self):
        kept = pd.Series(self.half.values, index=self.windows).groupby(level=0).first()
        kept = kept[kept != ""]
        for (before, a), (after, b) in zip(list(kept.items()), list(kept.items())[1:]):
            if a != b or after != before + 1:
                self.assertEqual(after - before, search.GAP + 1)

    def test_each_attack_has_an_early_and_a_late_half(self):
        kept = pd.Series(self.half.values, index=self.windows).groupby(level=0).first()
        self.assertEqual((set(kept[102:119]), set(kept[122:139])), ({"early"}, {"late"}))
        # The two overlapping attacks are one period, cut where half of their windows are over.
        periods = search.borders(self.windows, self.types)
        self.assertEqual([p[0] for p in periods], [0, 100, 140, 300, 421])
        # 171 attack windows: 50 before window 350, then two in each. Number 86 is in window 367.
        self.assertEqual(periods[3], (300, 367, 421))
        self.assertTrue(all(a[2] == b[0] for a, b in zip(periods, periods[1:])))

    def test_a_day_without_attacks_is_cut_in_the_middle(self):
        nothing = attacks(("DoS Hulk", 1, 1)).iloc[:0]
        self.assertEqual(search.borders(self.windows, nothing), [(0, 500, 1000)])

    def test_friday_is_never_loaded(self):
        self.assertEqual(search.DAYS, ["monday", "tuesday", "wednesday", "thursday"])


class SettingsTests(unittest.TestCase):
    def test_sixty_different_settings_with_allowed_inputs_only(self):
        settings = search.planned_settings()
        self.assertEqual(len({s["name"] for s in settings}), 60)
        self.assertIn(search.CURRENT, {s["name"] for s in settings})
        self.assertLessEqual(len(EXTRA), 3)
        for setting in settings:
            self.assertIn(setting["features"], (FEATURES, FEATURES + EXTRA))

    def test_every_setting_can_be_trained(self):
        random = np.random.default_rng(1)
        rows = pd.DataFrame(random.random((300, 10)) * 100, columns=FEATURES + EXTRA)
        rows["attack"] = (rows["ports"] > 80).astype(int)
        rows["scans"] = (rows["ports"] > 90)
        for setting in search.planned_settings():
            if "200" in setting["name"] or "300" in setting["name"]:
                continue   # the same code with more trees or rounds
            with self.subTest(setting["name"]):
                scores = search.scores_for(setting, 1, rows, rows, ["scans"])
                self.assertEqual([len(s) for s in scores.values()], [300, 300])


class LevelTests(unittest.TestCase):
    def test_the_level_respects_the_false_alarm_limit(self):
        test = pd.DataFrame({name: False for name in dict.fromkeys(search.FAMILIES.values())}, index=range(6))
        test.loc[[0, 1], "scans"] = test.loc[[2, 3], "floods"] = True
        test["attack"] = [1, 1, 1, 1, 0, 0]
        score = np.array([0.9, 0.4, 0.9, 0.9, 0.62, 0.31])
        scores = {"time": score, "scans": score, "floods": score}
        self.assertEqual(search.best_level(scores, test, 2)["level"], 0.35)   # all four, one false
        self.assertEqual(search.best_level(scores, test, 0)["level"], 0.65)   # none allowed
        result = search.count(scores, test, 0.5)
        self.assertEqual((result["caught"]["scans"], result["false_alarms"]), (1, 1))
        self.assertEqual(search.search_score(result, test), 0.75)


class RuleTests(unittest.TestCase):
    def runs(self, scans=40, floods=20, alarms=10, unseen=5, wobble=0):
        return [dict(caught=dict(scans=scans + wobble * (i % 2), floods=floods),
                     left_out=dict(scans=unseen, floods=unseen), false_alarms=alarms) for i in range(10)]

    def verdict(self, **changes):
        return search.beats(self.runs(), self.runs(**changes))

    def test_clearly_more_of_one_and_nothing_worse_wins(self):
        self.assertEqual(self.verdict(scans=43), [])
        self.assertEqual(self.verdict(floods=23, alarms=9), [])

    def test_a_small_gain_or_a_shaky_one_does_not_win(self):
        self.assertIn("clearly", self.verdict(scans=42)[0])
        self.assertIn("clearly", self.verdict(scans=41, wobble=8)[0])   # +5 on average, but jumpy
        self.assertIn("clearly", self.verdict()[0])

    def test_nothing_may_get_worse(self):
        self.assertIn("fewer floods", self.verdict(scans=50, floods=19)[0])
        self.assertIn("more false alarms", self.verdict(scans=50, alarms=11)[0])
        self.assertIn("left out", self.verdict(scans=50, unseen=3)[0])


if __name__ == "__main__":
    unittest.main()
