"""The ordered CICFlowMeter inputs shared by training and recorded-flow replay."""

import numpy as np
import pandas as pd


FEATURES = [
    "Flow Duration",
    "Total Fwd Packet",
    "Total Bwd packets",
    "Total Length of Bwd Packet",
    "Fwd Act Data Pkts",
    "Fwd RST Flags",
    "Bwd RST Flags",
    "FIN Flag Count",
    "SYN Flag Count",
    "PSH Flag Count",
    "ACK Flag Count",
    "URG Flag Count",
]


def features(frame: pd.DataFrame) -> pd.DataFrame:
    """Select by name so labels, replay offsets and identifiers never reach the model."""
    if not frame.columns.is_unique:
        raise ValueError("Duplicate column names")
    missing = [name for name in FEATURES if name not in frame]
    if missing:
        raise ValueError(f"Missing radar features: {missing}")
    inputs = frame.loc[:, FEATURES].apply(pd.to_numeric, errors="raise")
    values = inputs.to_numpy(dtype=np.float64, na_value=np.nan)
    if (not np.isfinite(values).all() or (values < 0).any()
            or (values >= 2**63).any() or (values != np.floor(values)).any()):
        raise ValueError("Radar features must be finite nonnegative integers in int64 range")
    return inputs.astype("int64")
