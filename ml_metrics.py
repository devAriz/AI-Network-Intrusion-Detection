"""Suspicious is positive. All rates are fractions, confusion order TN FP / FN TP."""
import math

import numpy as np
from sklearn.metrics import average_precision_score, precision_recall_curve, roc_auc_score


TARGETS = {"accuracy": .90, "recall": .90, "precision": .85, "f1": .87, "fpr": .02}


def divide(a, b):
    return a / b if b else 0.


def counts(tn, fp, fn, tp):
    tn, fp, fn, tp = map(int, (tn, fp, fn, tp))
    recall = divide(tp, tp+fn)
    specificity = divide(tn, tn+fp)
    return {
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
        "accuracy": divide(tp+tn, tp+tn+fn+fp),
        "precision": divide(tp, tp+fp), "recall": recall,
        "f1": divide(2*tp, 2*tp+fn+fp), "f2": divide(5*tp, 5*tp+4*fn+fp),
        "balanced_accuracy": (recall+specificity)/2,
        "mcc": divide(tp*tn-fp*fn, math.sqrt((tp+fp)*(tp+fn)*(tn+fp)*(tn+fn))),
        "fpr": divide(fp, fp+tn), "fnr": divide(fn, fn+tp),
    }


def at_threshold(truth, scores, threshold):
    y = np.asarray(truth, dtype=bool)
    score = np.asarray(scores, dtype=float)
    if (score.shape != y.shape or y.ndim != 1 or not y.size or not 0 <= threshold <= 1
            or not np.isfinite(score).all() or (score < 0).any() or (score > 1).any()):
        raise ValueError("Expected one finite score in [0, 1] per record and a valid threshold.")
    p = score >= threshold
    return counts((~y & ~p).sum(), (~y & p).sum(), (y & ~p).sum(), (y & p).sum())


def ranking_metrics(y, scores):
    if np.unique(y).size != 2:
        raise ValueError("Both classes are necessary to assess discrimination.")
    return {
        "roc_auc": float(roc_auc_score(y, scores)),
        "average_precision": float(average_precision_score(y, scores)),
        "brier": float(np.mean((np.asarray(scores)-np.asarray(y, dtype=float))**2)),
    }


def meets(metrics):
    return all(metrics[key] <= target if key == "fpr" else metrics[key] >= target
               for key, target in TARGETS.items())


def preference(m):
    """Rank feasibility first. A miss of one point of FPR costs five recall points.

    Falling short of any other minimum costs one point per point. Among
    feasible choices maximize recall first, then F2 and fewer false alarms.
    """
    shortfall = sum(max(0., target-m[key]) for key, target in TARGETS.items() if key != "fpr")
    shortfall += 5*max(0., m["fpr"]-TARGETS["fpr"])
    return meets(m), -shortfall, m["recall"], m["f2"], -m["fpr"], m["precision"]


def operating_points(y, scores):
    """Only call on out-of-fold training predictions. No optimizers on test data."""
    rank = ranking_metrics(y, scores)
    options = [(t/100, at_threshold(y, scores, t/100)) for t in range(1, 100)]
    best, metrics = max(options, key=lambda x: (*preference(x[1]), -abs(.5-x[0])))
    return {"default": {"threshold": .50, **options[49][1], **rank},
            "tuned": {"threshold": best, **metrics, **rank}}


def assessment(y, scores, threshold):
    point = at_threshold(y, scores, threshold)
    return {"threshold": threshold, **point, **ranking_metrics(y, scores)}


def pr_points(y, scores):
    """Draw actual PR points, retaining the ends and limiting the SVG size."""
    precision, recall, _ = precision_recall_curve(y, scores)
    # Sampling in recall as well as index preserves both the steep end and plateau.
    steps = np.linspace(0, 1, 151)
    indices = np.unique(np.r_[np.round(steps*(len(recall)-1)).astype(int),
                              np.searchsorted(-recall, -steps).clip(max=len(recall)-1)])
    return [[float(recall[i]), float(precision[i])] for i in indices]
