r"""Stage 5 BASELINE (frozen copy of the working Stage 5 app; do not edit).

How to run (from the project folder):
    .\.venv\Scripts\python.exe -m streamlit run app.py

Then open the address it prints (normally http://localhost:8501) in a browser.
Upload an unlabeled CSV and see Normal or Suspicious for every row.

All checking and predicting is done by predict_csv.py (Stage 4), so the
dashboard and the command line always follow the same rules and give the
same answers. .streamlit/config.toml makes the app listen only on this computer
(localhost) and turns off Streamlit's usage statistics.
"""

import csv
import io
import os

import pandas as pd
import streamlit as st

import predict_csv

# Paths are found next to this file, so the app also works if launched from another folder.
PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
EXAMPLE_NAME = os.path.join("data", "example_unlabeled.csv")
MODEL_PATH = os.path.join(PROJECT_FOLDER, predict_csv.DEFAULT_MODEL)

# Colouring each row is slow for very large tables, so only do it up to this size.
MAX_STYLED_ROWS = 5000


@st.cache_resource
def get_model():
    """Load the Stage 3 tree once and share it between page refreshes."""
    return predict_csv.load_model(MODEL_PATH)


@st.cache_data(max_entries=5)
def check_and_predict(file_bytes):
    """Cached, so ticking a box doesn't re-check and re-predict the same file."""
    return _check_and_predict(file_bytes, get_model())


def _check_and_predict(file_bytes, model):
    """Run the Stage 4 checks on raw file bytes, then predict every row.

    Returns (header, rows, predictions) or raises predict_csv.InputError.
    """
    try:
        # utf-8-sig also accepts files saved by Excel, which start with a hidden BOM mark.
        text = file_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise predict_csv.InputError("the file is not valid UTF-8 text. Save it as 'CSV UTF-8'.")
    # newline="" lets the csv module handle line endings itself, as in Stage 4.
    header, rows, features = predict_csv.read_rows(io.StringIO(text, newline=""))
    return header, rows, predict_csv.predict(model, features)


def unique_names(names):
    """Make column names unique for the on-screen table (e.g. two 'note' columns)."""
    result = []
    for name in names:
        candidate, number = name, 1
        # Keep counting until the name is free, so 'note, note, note (2)' still works.
        while candidate in result or candidate == predict_csv.OUTPUT_COLUMN:
            number += 1
            candidate = f"{name} ({number})"
        result.append(candidate)
    return result


def results_csv(header, rows, predictions):
    """The same output format as predict_csv.py, for the download button."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([*header, predict_csv.OUTPUT_COLUMN])
    for row, label in zip(rows, predictions):
        writer.writerow([*row, label])
    return buffer.getvalue().encode("utf-8")


def highlight_suspicious(row):
    colour = "background-color: rgba(220, 53, 69, 0.18)" if row["prediction"] == "Suspicious" else ""
    return [colour] * len(row)


def main():
    st.set_page_config(page_title="Network Intrusion Detector", layout="wide")
    st.title("AI-Based Network Intrusion Detection")
    st.write("Upload a CSV of network connections. The Stage 3 decision tree labels each "
             "row **Normal** or **Suspicious** using only `duration_seconds`, `bytes_sent` "
             "and `bytes_received`.")

    try:
        get_model()
    except predict_csv.InputError as error:
        st.error(f"The model could not be loaded: {error}")
        st.stop()

    uploaded = st.file_uploader("Unlabeled CSV file", type=["csv"])
    use_example = st.checkbox(f"Use the example file instead ({EXAMPLE_NAME})")

    if uploaded is not None:
        name, file_bytes = uploaded.name, uploaded.getvalue()
    elif use_example:
        name = EXAMPLE_NAME
        with open(os.path.join(PROJECT_FOLDER, EXAMPLE_NAME), "rb") as f:
            file_bytes = f.read()
    else:
        st.info("Choose a CSV file above, or tick the box to use the example file.")
        st.stop()

    try:
        header, rows, predictions = check_and_predict(file_bytes)
    except predict_csv.InputError as error:
        # The message names the data row (counting from 1 after the header) and
        # the column, e.g. "data row 2, column 'bytes_sent' has 'abc'".
        st.error(f"**{name} could not be used:** {error}\n\n"
                 "No predictions were made. Fix the file and upload it again.")
        st.stop()

    normal = predictions.count("Normal")
    suspicious = predictions.count("Suspicious")

    st.subheader(f"Results for {name}")
    total_col, normal_col, suspicious_col = st.columns(3)
    total_col.metric("Records", len(rows))
    normal_col.metric("Normal", normal)
    suspicious_col.metric("Suspicious", suspicious)

    table = pd.DataFrame(rows, columns=unique_names(header), dtype="string")
    table["prediction"] = predictions
    # Number rows from 1, the same way the error messages count data rows.
    table.index = pd.RangeIndex(1, len(table) + 1, name="data row")

    if st.checkbox("Show only Suspicious rows"):
        table = table[table["prediction"] == "Suspicious"]
    if len(table) <= MAX_STYLED_ROWS:
        st.dataframe(table.style.apply(highlight_suspicious, axis=1), width="stretch")
    else:
        st.caption(f"More than {MAX_STYLED_ROWS} rows, so Suspicious rows are not shaded. "
                   "Use 'Show only Suspicious rows' to see them.")
        st.dataframe(table, width="stretch")

    st.download_button("Download predictions as CSV",
                       data=results_csv(header, rows, predictions),
                       file_name="predictions.csv", mime="text/csv")

    st.caption("This is a learning exercise, not a real security tool. The model learned from "
               "1998 simulated traffic (NSL-KDD) and, on held-out data, caught only 44% of attacks. "
               "'Suspicious' means the numbers look like past attack records, not proof of an attack.")


main()
