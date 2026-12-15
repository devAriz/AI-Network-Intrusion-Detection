r"""Compare two fixed Stage 6 forest settings on training folds only.

    python validation_sensitivity.py data\prepared\nsl_kdd_train_extended.csv

This diagnostic writes no files and does not choose a model. Equal-fold F1 is
the original selection rule. Pooled F1 counts each validation prediction once.
"""

import argparse
import csv
import sys

from train_compare import (FAMILIES, FOLDS, SEED, assign_folds, average, load_table,
                           split_rows, validation_scores)
from train_model import LABELS, metrics_from_matrix


def main():
    parser = argparse.ArgumentParser(description="Check how fold size affects validation F1.")
    parser.add_argument("input_csv", help="Extended training CSV from prepare_extended.py")
    args = parser.parse_args()

    table = load_table(args.input_csv)
    heldout = split_rows(table, SEED)
    train = table[~table["row_number"].isin(heldout)]
    folds = assign_folds(train, SEED)
    print(f"Training only: {len(train)} records in {FOLDS} grouped folds, seed {SEED}")
    print("Fold    Rows   Normal   Suspicious   Suspicious share")
    for k in range(FOLDS):
        part = train[folds == k]
        normal, suspicious = (int((part["label"] == label).sum()) for label in LABELS)
        print(f"{k+1:>4} {len(part):>7} {normal:>8} {suspicious:>12} {suspicious/len(part):>17.2%}")

    spec = FAMILIES["rf_ext"]
    for settings in spec["grid"]:
        if settings["max_depth"] != 16:
            continue
        print(f"\nNine-feature forest, depth 16, minimum samples per leaf {settings['min_samples_leaf']}")
        print("Fold   True normal   False alarms   Missed attacks   Caught attacks       F1")
        scores = validation_scores(train, folds, spec, settings)
        pooled = [[0, 0], [0, 0]]
        for k, result in enumerate(scores, start=1):
            matrix = result["confusion_matrix"]
            (tn, fp), (fn, tp) = matrix
            print(f"{k:>4} {tn:>13} {fp:>14} {fn:>16} {tp:>16} {result['f1']:>8.5f}")
            for i in range(2):
                for j in range(2):
                    pooled[i][j] += matrix[i][j]
        if sum(map(sum, pooled)) != len(train):
            raise ValueError("Expected one validation prediction per training record.")
        print(f"Equal-fold mean F1: {average(scores)['f1']:.5f}")
        print(f"Pooled F1:          {metrics_from_matrix(pooled)['f1']:.5f}")
    print("\nThe original selection uses equal-fold mean F1. No model or saved results changed.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"ERROR: {error}")
