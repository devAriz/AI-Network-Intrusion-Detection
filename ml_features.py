"""Read and check NSL-KDD, preserving the 1-based Stage 3 row alignment.

Field order comes from KDDTrain+.arff. We keep the dashboard's three column
aliases. Only the lists below can reach a classifier. The raw attack string
and the difficulty supplied by the dataset authors are not observations.
"""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TRAIN = ROOT / "data/raw/KDDTrain+.txt"
TRAIN_SHA = "1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95"
TEST_SHA = "fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84"
CATEGORIES = ["protocol_type", "service", "flag"]
RAW = """
duration_seconds protocol_type service flag bytes_sent bytes_received land wrong_fragment urgent
hot num_failed_logins logged_in num_compromised root_shell su_attempted num_root
num_file_creations num_shells num_access_files num_outbound_cmds is_host_login is_guest_login
count srv_count serror_rate srv_serror_rate rerror_rate srv_rerror_rate same_srv_rate
diff_srv_rate srv_diff_host_rate dst_host_count dst_host_srv_count dst_host_same_srv_rate
dst_host_diff_srv_rate dst_host_same_src_port_rate dst_host_srv_diff_host_rate
dst_host_serror_rate dst_host_srv_serror_rate dst_host_rerror_rate dst_host_srv_rerror_rate
""".split()
BASIC = ["duration_seconds", "bytes_sent", "bytes_received"]
NINE = BASIC + CATEGORIES + ["land", "wrong_fragment", "urgent"]
# Fixed before fitting. Cover volume, connection state, content and both
# history windows. This reduced schema can be produced without a fitted selector.
COMPACT = BASIC + CATEGORIES + [
    "hot", "logged_in", "count", "srv_count", "serror_rate", "same_srv_rate",
    "dst_host_srv_count", "dst_host_same_src_port_rate", "dst_host_diff_srv_rate",
    "dst_host_rerror_rate",
]
# Field 20 is a documented placeholder, always zero in our development set.
FULL = NINE + [name for name in RAW[9:] if name != "num_outbound_cmds"]
SCHEMAS = {"basic": BASIC, "nine": NINE, "compact": COMPACT, "full": FULL}
BINARY = ["land", "logged_in", "root_shell", "is_host_login", "is_guest_login"]
KINDS = {name: "rate" if name.endswith("_rate") else "count" for name in RAW}
KINDS.update(dict.fromkeys(CATEGORIES, "category"))
KINDS.update(dict.fromkeys(BINARY, "zero_or_one"))
KINDS.update(duration_seconds="duration", su_attempted="su")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checked_frame(path, expected_hash, expected_rows):
    """Reject modified raw files, missing values, malformed fields and invalid ranges."""
    import numpy as np
    import pandas as pd

    if sha256(path) != expected_hash:
        raise ValueError(f"Wrong SHA-256 for {Path(path).name}. Keep the documented source bytes.")
    source = pd.read_csv(path, header=None, encoding="ascii", skip_blank_lines=False)
    if source.shape != (expected_rows, 43) or source.isna().any().any():
        raise ValueError(f"Expected {expected_rows} complete records of 43 fields.")
    source.columns = RAW + ["attack_type", "difficulty"]
    for name in RAW + ["difficulty"]:
        values = source[name]
        if name in CATEGORIES:
            valid = values.str.fullmatch("[a-zA-Z0-9_]+")
            if name == "protocol_type":
                valid &= values.isin(["tcp", "udp", "icmp"])
        else:
            kind = KINDS.get(name, "count")
            values = pd.to_numeric(values, errors="raise")
            valid = np.isfinite(values) & (values >= 0)
            if kind == "rate":
                valid &= values <= 1
            else:
                valid &= values % 1 == 0
                if kind == "zero_or_one":
                    valid &= values <= 1
                if kind == "su":
                    valid &= values <= 2
                if name == "difficulty":
                    valid &= values <= 21
        if not valid.all():
            raise ValueError(f"Invalid {name} on raw row {int(np.flatnonzero(~valid)[0])+1}")
    if not source.attack_type.str.fullmatch("[a-z][a-z0-9_]*").all():
        raise ValueError("Invalid label in the source.")
    source["label"] = np.where(source.attack_type == "normal", "Normal", "Suspicious")
    source.index = pd.RangeIndex(1, len(source)+1, name="row_number")
    return source


def partitions():
    """Keep the original held-out groups intact. Never read KDDTest+ here."""
    from train_model import grouped_split

    table = checked_frame(TRAIN, TRAIN_SHA, 125973)
    rows = [(i, (duration, sent, received), None) for i, duration, sent, received
            in table[BASIC].itertuples(name=None)]
    historical, distinct = grouped_split(rows, 42)
    train = table.loc[~table.index.isin(historical)].copy()
    if (len(train), distinct, int((train.label == "Suspicious").sum())) != (100778, 42355, 57098):
        raise ValueError("Seed-42 partition does not match the preserved training population.")
    if train.num_outbound_cmds.ne(0).any():
        raise ValueError("Reconsider the excluded feature for this dataset version.")
    return train, table.loc[table.index.isin(historical)].copy()


def group_ids(frame, columns):
    """Integer identities based only on the specified raw inputs, never on labels."""
    return frame.groupby(columns, sort=True, observed=True, dropna=False).ngroup().to_numpy()


def profile(train):
    """Describe possible redundancies using the development portion only."""
    numeric = train[[c for c in RAW if c not in CATEGORIES]]
    correlations = numeric.corr(method="spearman")
    pairs = []
    for i, left in enumerate(numeric):
        for right in numeric.columns[i+1:]:
            rho = correlations.loc[left, right]
            if abs(rho) >= 0.90:
                pairs.append({"left": left, "right": right, "spearman": float(rho)})
    return {
        "development_rows": len(train),
        "constants": [name for name in RAW if train[name].nunique() <= 1],
        "inputs": {name: {
            "field": RAW.index(name)+1, "kind": KINDS[name],
            "unique": int(train[name].nunique()), "missing": int(train[name].isna().sum()),
            "categories": sorted(train[name].unique().tolist()) if name in CATEGORIES else None,
            "range": None if name in CATEGORIES else [float(train[name].min()), float(train[name].max())],
        } for name in RAW},
        "strong_rank_correlations": pairs,
    }
