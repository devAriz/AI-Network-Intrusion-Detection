"""Explain one prediction of the default decision tree (dt_3) in plain English.

A decision tree asks one yes/no question at a time, such as "is bytes_sent at most 28.5?".
Each answer leads to another question, until the row reaches a leaf (an end point) that
holds the label. This file reads those questions from the saved model and writes them as
sentences. It describes the model's rule. It does not prove that a row is an attack.

serve_dashboard.py uses it for the "Why was this flagged?" part of the Alerts page.
"""

import numpy as np

MODEL_ID = "dt_3"
PLAIN_NAMES = {"duration_seconds": "duration in seconds", "bytes_sent": "bytes sent",
               "bytes_received": "bytes received"}


def explain(model, values):
    """Follow one row through the tree. `values` are its three inputs in model.features order."""
    tree = model.estimator.tree_
    row = np.array([values], dtype=np.float64)     # the same number type predict_csv.py uses

    # The numbers of the nodes this row visits, from the first question down to its leaf.
    path = [int(node) for node in model.estimator.decision_path(row).indices]

    steps = []
    for node, next_node in zip(path, path[1:]):
        column = tree.feature[node]
        # The left branch always means "at most the limit" and the right one "more than" it.
        # Reading the branch the row really took avoids repeating the comparison ourselves.
        went_left = next_node == tree.children_left[node]
        comparison = "is at most" if went_left else "is more than"
        steps.append(f"{PLAIN_NAMES[model.features[column]]} {values[column]:,.15g} "
                     f"{comparison} {tree.threshold[node]:,.15g}")

    # scikit-learn stores each leaf's class shares, so share x rows gives back the counts.
    leaf = path[-1]
    total = int(tree.n_node_samples[leaf])
    shares = tree.value[leaf][0]
    counts = {str(name): round(float(share) * total)
              for name, share in zip(model.estimator.classes_, shares)}
    # The leaf's label is the class with the most training records in it.
    label = str(model.estimator.classes_[shares.argmax()])
    return {"steps": steps, "label": label, "training_counts": counts, "training_total": total}
