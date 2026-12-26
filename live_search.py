"""Look for a better live model with Monday to Thursday only. Friday is never opened here.

    .\\.venv312\\Scripts\\python.exe live_search.py search --data PATH\\CICIDS2017_improved.zip
    .\\.venv312\\Scripts\\python.exe live_search.py decide --data PATH\\CICIDS2017_improved.zip

The plan and the winning rule were written first: documentation/LIVE_MODEL_SEARCH.md.
Every attack is cut into an early and a late half. "search" compares 60 settings on the early
halves. "decide" compares the best three with the current model on the late halves.
"""

import argparse
import json
import statistics
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import (ExtraTreesClassifier, HistGradientBoostingClassifier,
                              RandomForestClassifier)
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

import live_train
from live_features import EXTRA, FEATURES, GROUP, window_table
from radar_data import ARCHIVE_SHA256, sha256

DAYS = live_train.TRAIN_DAYS
RESULTS = Path(__file__).resolve().parent / "documentation/live_model_search.json"
GAP = 2                      # windows left out after every border, so neighbours are not split
LEVELS = [round(0.05 * i, 2) for i in range(1, 20)]
REPEATS = range(1, 11)
WORKERS = 6                  # leaves some of the laptop free; it does not change any result

# Dataset label -> attack family. Scans and floods are what the detector claims to find.
FAMILIES = {
    "Infiltration - Portscan": "scans", "DoS Hulk": "floods", "DoS GoldenEye": "floods",
    "FTP-Patator": "guessing", "SSH-Patator": "guessing",
    "DoS Slowloris": "slow DoS", "DoS Slowhttptest": "slow DoS", "Heartbleed": "Heartbleed",
    "Web Attack - Brute Force": "web attacks", "Web Attack - XSS": "web attacks",
    "Web Attack - SQL Injection": "web attacks", "Infiltration": "infiltration",
}
CLAIMED = ["scans", "floods"]


# ------------------------------------------------------------------------- the data
def borders(windows, types):
    """Cut one day into periods: each attack (overlapping ones together) and the time between.

    Returns (start, middle, end) for each period, in window numbers. An attack is cut where half
    of its attack windows are over. The time between attacks is cut in the middle.
    """
    attacks = []
    for start, end in types.groupby("label")["window"].agg(["min", "max"]).sort_values("min").values:
        if attacks and start <= attacks[-1][1]:
            attacks[-1][1] = max(attacks[-1][1], end)
        else:
            attacks.append([start, end])
    periods, begin = [], windows.min()
    for start, end in attacks:
        periods.append((begin, (begin + start) // 2, start))
        inside = types["window"].between(start, end)
        periods.append((start, int(np.ceil(types.loc[inside, "window"].median())), end + 1))
        begin = end + 1
    end = windows.max() + 1
    return [*periods, (begin, (begin + end) // 2, end)]


def cut(windows, types):
    """Return "early", "late" or "" (left out) for every window number of one day."""
    half = pd.Series("", index=windows.index)
    for start, middle, end in borders(windows, types):
        half[windows.between(start + GAP, middle - 1)] = "early"
        half[windows.between(middle + GAP, end - 1)] = "late"
    return half


def prepare_day(table, types, day):
    """One row per window with its numbers, its half and one true/false column per family."""
    rows = table.reset_index()
    rows["half"], rows["day"] = cut(rows["window"], types), day
    for family in dict.fromkeys(FAMILIES.values()):
        labels = [label for label, name in FAMILIES.items() if name == family]
        keys = pd.MultiIndex.from_frame(types.loc[types["label"].isin(labels), GROUP])
        rows[family] = table.index.isin(keys)
    return rows[rows["half"] != ""].drop(columns=["src", "dst"])


def load(archive):
    if sha256(Path(archive)) != ARCHIVE_SHA256:
        raise SystemExit("This is not the expected dataset file (wrong SHA-256).")
    live_train.window_table = lambda flows: window_table(flows, FEATURES + EXTRA)
    return pd.concat([prepare_day(*live_train.load_day(archive, day), day) for day in DAYS],
                     ignore_index=True)


# ------------------------------------------------------------------------- the 60 settings
def planned_settings():
    """30 models, each with the seven numbers and with all ten. Simpler ones come first."""
    def logistic(**options):
        # Counts and sizes have very long tails, so take the logarithm and put them on one scale.
        return lambda seed: make_pipeline(FunctionTransformer(np.log1p), StandardScaler(),
                                          LogisticRegression(max_iter=2000, **options))

    def forest(kind, trees, depth, leaf, **options):
        return lambda seed: kind(n_estimators=trees, max_depth=depth, min_samples_leaf=leaf,
                                 n_jobs=WORKERS, random_state=seed, **options)

    def boosting(rounds, rate, leaves, **options):
        return lambda seed: HistGradientBoostingClassifier(
            max_iter=rounds, learning_rate=rate, max_leaf_nodes=leaves, early_stopping=False,
            random_state=seed, **options)

    rf, et = RandomForestClassifier, ExtraTreesClassifier
    even, even_trees = dict(class_weight="balanced"), dict(class_weight="balanced_subsample")
    models = {
        "logistic C=0.01": logistic(C=0.01), "logistic C=1": logistic(C=1),
        "logistic C=100": logistic(C=100), "logistic C=1 balanced": logistic(C=1, **even),
        "forest 60 depth 6 leaf 3": forest(rf, 60, 6, 3),
        "forest 60 depth 12 leaf 3": forest(rf, 60, 12, 3),   # the current model's settings
        "forest 200 depth 8 leaf 5": forest(rf, 200, 8, 5),
        "forest 200 depth 12 leaf 3": forest(rf, 200, 12, 3),
        "forest 200 depth 12 leaf 10": forest(rf, 200, 12, 10),
        "forest 200 depth 20 leaf 1": forest(rf, 200, 20, 1),
        "forest 200 depth 12 leaf 3 most features": forest(rf, 200, 12, 3, max_features=0.7),
        "forest 200 depth 8 leaf 5 balanced": forest(rf, 200, 8, 5, **even_trees),
        "forest 200 depth 12 leaf 3 balanced": forest(rf, 200, 12, 3, **even_trees),
        "forest 200 depth 12 leaf 10 balanced": forest(rf, 200, 12, 10, **even_trees),
        "extra 60 depth 12 leaf 3": forest(et, 60, 12, 3),
        "extra 200 depth 12 leaf 3": forest(et, 200, 12, 3),
        "extra 200 depth 20 leaf 1": forest(et, 200, 20, 1),
        "extra 200 depth 20 leaf 3": forest(et, 200, 20, 3),
        "extra 200 depth 12 leaf 3 all features": forest(et, 200, 12, 3, max_features=1.0),
        "extra 200 depth 20 leaf 1 all features": forest(et, 200, 20, 1, max_features=1.0),
        "extra 200 depth 12 leaf 3 balanced": forest(et, 200, 12, 3, **even),
        "extra 200 depth 20 leaf 3 balanced": forest(et, 200, 20, 3, **even),
        "boosting 100 rate 0.1 leaves 15": boosting(100, 0.1, 15),
        "boosting 100 rate 0.1 leaves 31": boosting(100, 0.1, 31),
        "boosting 300 rate 0.05 leaves 7": boosting(300, 0.05, 7),
        "boosting 300 rate 0.05 leaves 15": boosting(300, 0.05, 15),
        "boosting 300 rate 0.05 leaves 31": boosting(300, 0.05, 31),
        "boosting 300 rate 0.05 leaves 15 careful": boosting(300, 0.05, 15, min_samples_leaf=50,
                                                             l2_regularization=1.0),
        "boosting 100 rate 0.1 leaves 31 balanced": boosting(100, 0.1, 31, **even),
        "boosting 300 rate 0.05 leaves 7 balanced": boosting(300, 0.05, 7, **even),
    }
    return [dict(name=f"{name}, {len(features)} numbers", features=features, make=make)
            for features in (FEATURES, FEATURES + EXTRA) for name, make in models.items()]


CURRENT = "forest 60 depth 12 leaf 3, 7 numbers"


# ------------------------------------------------------------------------- the two checks
def scores_for(setting, seed, train, test, families):
    """Attack scores for the test rows: once trained on everything ("time"), and once for each
    family with all attacks of that family taken out of the training rows."""
    def fit(rows):
        rows = rows.sample(frac=1, random_state=seed)   # a new row order for every seed
        model = setting["make"](seed).fit(rows[setting["features"]], rows["attack"])
        return model.predict_proba(test[setting["features"]])[:, 1]
    return {"time": fit(train), **{family: fit(train[~train[family]]) for family in families}}


def count(scores, test, level):
    """Windows caught and false alarms at one alert level."""
    caught = {family: int((test[family] & (scores["time"] >= level)).sum())
              for family in dict.fromkeys(FAMILIES.values())}
    left_out = {family: int((test[family] & (score >= level)).sum())
                for family, score in scores.items() if family != "time"}
    false_alarms = int(((test["attack"] == 0) & (scores["time"] >= level)).sum())
    return dict(level=level, false_alarms=false_alarms, caught=caught, left_out=left_out)


def search_score(result, test):
    """Average of four shares: scans and floods caught, in the time and the left-out check."""
    return statistics.mean(result[check][family] / int(test[family].sum())
                           for check in ("caught", "left_out") for family in CLAIMED)


def best_level(scores, test, most_false_alarms):
    """The level with the best search score that has no more false alarms than allowed.

    With equal scores, fewer false alarms win, and then the lower level.
    """
    results = [count(scores, test, level) for level in LEVELS]
    allowed = [r for r in results if r["false_alarms"] <= most_false_alarms]
    return max(allowed, key=lambda r: (search_score(r, test), -r["false_alarms"], -r["level"]),
               default=None)


def beats(current, candidate):
    """The winning rule. Both are lists of count() results for the same ten seeds.

    Returns the reasons why the candidate does NOT win. An empty list means it wins.
    """
    def values(runs, check, family):
        return [run[check][family] for run in runs]

    reasons, clearly = [], False
    for family in CLAIMED:
        old, new = values(current, "caught", family), values(candidate, "caught", family)
        gains = [b - a for a, b in zip(old, new)]
        gain, spread = statistics.mean(gains), max(statistics.stdev(old), statistics.stdev(new))
        if gain >= 3 and gain > 2 * spread and sum(g > 0 for g in gains) >= 9:
            clearly = True
        if gain < -0.5:
            reasons.append(f"catches fewer {family} ({gain:+.1f} windows)")
        unseen = (statistics.mean(values(candidate, "left_out", family))
                  - statistics.mean(values(current, "left_out", family)))
        if unseen < -1:
            reasons.append(f"catches fewer {family} when that family was left out ({unseen:+.1f})")
    if not clearly:
        reasons.insert(0, "does not catch clearly more scans or floods")
    alarms = [statistics.mean(run["false_alarms"] for run in runs) for runs in (current, candidate)]
    if alarms[1] > alarms[0]:
        reasons.append(f"more false alarms ({alarms[1]:.1f} instead of {alarms[0]:.1f})")
    return reasons


# ------------------------------------------------------------------------- the two steps
def save(**parts):
    saved = json.loads(RESULTS.read_text(encoding="utf-8")) if RESULTS.exists() else {}
    RESULTS.write_text(json.dumps({**saved, **parts}, indent=1) + "\n", encoding="utf-8",
                       newline="\n")


def search(rows):
    """Train on the late halves and score the early halves. Rank all planned settings."""
    train, test = rows[rows["half"] == "late"], rows[rows["half"] == "early"]
    settings, results = planned_settings(), []
    current = next(s for s in settings if s["name"] == CURRENT)
    limit = count(scores_for(current, 42, train, test, []), test, live_train.THRESHOLD)
    print("Current model, false alarms on the early halves:", limit["false_alarms"], flush=True)
    for number, setting in enumerate(settings, 1):
        began = time.monotonic()
        scores = scores_for(setting, 42, train, test, CLAIMED)
        best = best_level(scores, test, limit["false_alarms"])
        if best:
            results.append(dict(name=setting["name"], score=round(search_score(best, test), 4), **best))
            print(f"{number:2} {results[-1]['score']:.3f} level {best['level']:.2f} "
                  f"false alarms {best['false_alarms']:3} {setting['name']} "
                  f"({time.monotonic() - began:.0f} s)", flush=True)
    results.sort(key=lambda r: (-r["score"], r["false_alarms"]))   # equal ones: simpler first
    save(search=dict(false_alarm_limit=limit, windows=windows_in(test), ranking=results))
    print("\nBest three:", *[f"{r['name']} at {r['level']}" for r in results[:3]], sep="\n  ")


def windows_in(test):
    hours = len(test[["day", "window"]].drop_duplicates()) / 120
    return dict(hours=round(hours, 2), normal=int((test["attack"] == 0).sum()),
                **{family: int(test[family].sum()) for family in dict.fromkeys(FAMILIES.values())})


def decide(rows):
    """Train on the early halves and score the late halves, ten times. Apply the rule."""
    train, test = rows[rows["half"] == "early"], rows[rows["half"] == "late"]
    settings = {s["name"]: s for s in planned_settings()}
    best = json.loads(RESULTS.read_text(encoding="utf-8"))["search"]["ranking"][:3]
    compared = [("current", CURRENT, live_train.THRESHOLD), *((r["name"], r["name"], r["level"]) for r in best)]
    runs = {name: [] for name, _, _ in compared}
    for seed in REPEATS:
        for name, setting, level in compared:
            scores = scores_for(settings[setting], seed, train, test, dict.fromkeys(FAMILIES.values()))
            runs[name].append(count(scores, test, level))
            print(seed, name, runs[name][-1], flush=True)
        save(decision=dict(windows=windows_in(test), runs=runs))   # keep what is finished
    verdicts = {name: beats(runs["current"], runs[name]) for name in runs if name != "current"}
    save(decision=dict(windows=windows_in(test), runs=runs, why_not=verdicts))
    print(json.dumps(verdicts, indent=1))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("step", choices=["search", "decide"])
    parser.add_argument("--data", required=True, help="path to CICIDS2017_improved.zip")
    args = parser.parse_args()
    {"search": search, "decide": decide}[args.step](load(args.data))


if __name__ == "__main__":
    main()
