"""Turn finished connections into the seven numbers the live model looks at.

Training (live_train.py) and live capture (live_detector.py) both call window_table().
Its input rows are only approximately the same in both places: the dataset's tool,
CICFlowMeter, splits traffic into connections by slightly different rules than
live_capture.py. The known differences are listed in documentation/LIVE_DETECTOR_PLAN.md.
"""

import pandas as pd

WINDOW_SECONDS = 30
WINDOW_US = WINDOW_SECONDS * 1_000_000   # times are whole microseconds, like the dataset

# One row of the model describes how one device behaved towards another for 30 seconds.
# The two addresses only decide which connections belong together. They are never inputs.
GROUP = ["src", "dst", "window"]
FEATURES = [
    "connections",     # how many connections finished
    "ports",           # how many different destination ports were tried
    "same_port",       # most connections made to any single port
    "no_reply_share",  # share of connections where no data came back (0 to 1)
    "avg_sent",        # average data bytes sent per connection
    "avg_received",    # average data bytes received per connection
    "avg_seconds",     # average length of a connection
]
# Tried in the model search only (documentation/LIVE_MODEL_SEARCH.md). live_v1 does not use them.
EXTRA = [
    "same_size_share",       # share of connections that sent the most common number of bytes
    "empty_share",           # share of connections that carried no data in either direction
    "ports_per_connection",  # different ports tried, divided by the number of connections
]


def window_of(end_us):
    """A connection belongs to the 30-second window in which it ended."""
    return end_us // WINDOW_US


def window_table(flows: pd.DataFrame, columns=FEATURES) -> pd.DataFrame:
    """Return one row of numbers for each source, destination and window.

    flows has one row per finished connection, with the columns
    src, dst, port, end_us, sent, received and seconds.
    """
    flows = flows.assign(window=window_of(flows["end_us"]), no_reply=flows["received"].eq(0))
    groups = flows.groupby(GROUP, observed=True, sort=True)
    table = groups.agg(
        connections=("port", "size"),
        ports=("port", "nunique"),
        no_reply_share=("no_reply", "mean"),
        avg_sent=("sent", "mean"),
        avg_received=("received", "mean"),
        avg_seconds=("seconds", "mean"),
    )
    per_port = flows.groupby([*GROUP, "port"], observed=True).size()
    table["same_port"] = per_port.groupby(level=GROUP, observed=True).max()
    if "same_size_share" in columns:
        per_size = flows.groupby([*GROUP, "sent"], observed=True).size()
        most_common = per_size.groupby(level=GROUP, observed=True).max()
        table["same_size_share"] = most_common / table["connections"]
        empty = flows["sent"].eq(0) & flows["received"].eq(0)
        table["empty_share"] = empty.groupby([flows[k] for k in GROUP], observed=True).mean()
        table["ports_per_connection"] = table["ports"] / table["connections"]
    return table[columns].astype(float)
