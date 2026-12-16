r"""Stage 6: presentation dashboard for the network intrusion detection project.

How to run (from the project folder):
    .\.venv\Scripts\python.exe -m streamlit run app.py

Six views, chosen in the sidebar:
    Overview           totals and a Normal vs Suspicious chart for the loaded data
    Analyze CSV        expected columns, file checks, results table, filters, export
    Alerts             every row flagged Suspicious, with its measurements
    Attack Statistics  detected and missed attacks by known test-set category
    About the Model    dataset, inputs, and workflow
    Model Performance  measured results from artifacts\stage6\evaluation.json

All checking and predicting is done by predict_csv.py, so the dashboard and the
command line give the same answers and the same error messages. The Stage 5 app is
kept unchanged as app_stage5_baseline.py.
"""

import csv
import io
import json
import os
import re

import streamlit as st

import predict_csv

try:
    import altair as alt
    import pandas as pd
except ImportError as error:
    st.error("The dashboard could not load its chart or table libraries. "
             "Check the Python environment against requirements.txt.")
    st.code(str(error))
    st.stop()

PROJECT_FOLDER = os.path.dirname(os.path.abspath(__file__))
EVALUATION_PATH = os.path.join(PROJECT_FOLDER, "artifacts", "stage6", "evaluation.json")
HELDOUT_PATH = os.path.join(PROJECT_FOLDER, "artifacts", "stage6", "heldout_predictions.csv")

# The models the dashboard offers. "family" links each one to its results in evaluation.json.
MODELS = {
    "Decision tree, 3 features (original Stage 3)":
        {"path": os.path.join("artifacts", "stage3", "model.joblib"), "family": "dt_3",
         "demo": os.path.join("data", "example_unlabeled.csv")},
    "Random forest, 3 features":
        {"path": os.path.join("artifacts", "stage6", "rf_3features.joblib"), "family": "rf_3",
         "demo": os.path.join("data", "example_unlabeled.csv")},
    "Decision tree, 9 basic features":
        {"path": os.path.join("artifacts", "stage6", "dt_extended.joblib"), "family": "dt_ext",
         "demo": os.path.join("data", "example_extended.csv")},
    "Random forest, 9 basic features":
        {"path": os.path.join("artifacts", "stage6", "rf_extended.joblib"), "family": "rf_ext",
         "demo": os.path.join("data", "example_extended.csv")},
}
DEFAULT_MODEL = "Decision tree, 3 features (original Stage 3)"
REAL_SAMPLE = os.path.join("data", "demo_heldout_sample.csv")
PAGES = ["Overview", "Analyze CSV", "Alerts", "Attack Statistics",
         "Model Performance", "About the Model"]

# One colour per label, used by every chart (blue/orange is readable for colour-blind viewers).
COLOURS = {"Normal": "#4C9AFF", "Suspicious": "#F28C38"}
LABEL_SCALE = alt.Scale(domain=list(COLOURS), range=list(COLOURS.values()))
MAX_STYLED_ROWS = 5000
MAX_ALERT_CARDS = 30

COLUMN_HELP = {
    "duration_seconds": ("seconds", "nonnegative number, e.g. 0, 2, 0.5"),
    "bytes_sent": ("bytes from the side that started the connection", "nonnegative whole number"),
    "bytes_received": ("bytes that came back", "nonnegative whole number"),
    "protocol_type": ("network protocol", "tcp, udp or icmp"),
    "service": ("service on the destination", "an NSL-KDD service name, e.g. http, ftp_data, private"),
    "flag": ("connection status", "an NSL-KDD flag, e.g. SF (normal), S0 (no reply), REJ (refused)"),
    "land": ("same host and port at both ends?", "0 or 1"),
    "wrong_fragment": ("number of wrong fragments", "nonnegative whole number"),
    "urgent": ("number of urgent packets", "nonnegative whole number"),
}
ATTACK_EXPLANATIONS = {
    "warezclient": "downloading illegally shared files from an FTP server.",
    "nmap": "a network scan with the nmap tool.",
    "guess_passwd": "repeatedly guessing a password.",
    "satan": "an automated scanner looking for weaknesses.",
    "buffer_overflow": "sending oversized input to take over a program.",
    "ipsweep": "pinging many addresses to find which machines are switched on.",
    "warezmaster": "uploading illegally shared files to an FTP server.",
    "back": "a web-server attack that sends huge requests.",
    "teardrop": "sending broken, overlapping packet fragments.",
    "portsweep": "checking many ports to see which services are open.",
}
SERVICE_EXPLANATIONS = {
    "eco_i": "ICMP echo request (a 'ping')",
    "ecr_i": "ICMP echo reply (the answer to a ping)",
    "ftp_data": "file transfer data",
    "finger": "the old 'finger' user-lookup service",
    "http": "web traffic",
    "telnet": "remote login",
}


# ---------------------------------------------------------------- data helpers
@st.cache_resource
def get_model(model_name):
    """Load each model file once and share it between page refreshes."""
    return predict_csv.load_model(os.path.join(PROJECT_FOLDER, MODELS[model_name]["path"]))


@st.cache_data
def read_evaluation(modified):
    """Include the file timestamp in the cache key so retraining refreshes the page."""
    with open(EVALUATION_PATH, encoding="utf-8") as f:
        return json.load(f)


def get_evaluation():
    return read_evaluation(os.stat(EVALUATION_PATH).st_mtime_ns)


# Each cached entry keeps a whole upload in memory, so keep only the last two.
@st.cache_data(max_entries=2)
def analyze(file_bytes, model_name):
    """Check the file with the Stage 4 rules for this model, then predict every row."""
    model = get_model(model_name)
    text = predict_csv.decode_upload(file_bytes)
    header, rows, values = predict_csv.read_rows(io.StringIO(text, newline=""),
                                                 model.features, model.categories)
    return header, rows, predict_csv.predict(model, values)


def safe(text):
    """Show user-supplied text (file names, cell values) literally, never as Markdown.

    Without this, a cell such as ![x](https://...) would make the browser fetch a remote
    image, and $...$ or [link](...) would be formatted.
    """
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>$~:])", r"\\\1", str(text))


def feature_column_names(table, features):
    """The table's column for each model input (headers may have spaces around them)."""
    by_trimmed = {}
    for column in table.columns:
        by_trimmed.setdefault(column.strip(), column)
    return [by_trimmed[f] for f in features]


def read_project_file(relative_path):
    with open(os.path.join(PROJECT_FOLDER, relative_path), "rb") as f:
        return f.read()


def unique_names(names):
    """Make column names unique for on-screen tables (e.g. two 'note' columns)."""
    result = []
    for name in names:
        candidate, number = name, 1
        while candidate in result or candidate == predict_csv.OUTPUT_COLUMN:
            number += 1
            candidate = f"{name} ({number})"
        result.append(candidate)
    return result


def results_table(header, rows, predictions):
    table = pd.DataFrame(rows, columns=unique_names(header), dtype="string")
    table["prediction"] = predictions
    # Number rows from 1, the same way the error messages count data rows.
    table.index = pd.RangeIndex(1, len(table) + 1, name="data row")
    table.attrs["header"] = list(header)   # the file's own column names, for export
    return table


def to_csv_bytes(table):
    """The same format as predict_csv.py output: the file's original header plus 'prediction'."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([*table.attrs.get("header", list(table.columns)[:-1]), predict_csv.OUTPUT_COLUMN])
    writer.writerows(table.itertuples(index=False))
    return buffer.getvalue().encode("utf-8")


def shade_suspicious(row):
    colour = "background-color: rgba(242, 140, 56, 0.22)" if row["prediction"] == "Suspicious" else ""
    return [colour] * len(row)


def show_table(table):
    if len(table) <= MAX_STYLED_ROWS:
        st.dataframe(table.style.apply(shade_suspicious, axis=1), width="stretch")
    else:
        st.caption(f"More than {MAX_STYLED_ROWS:,} rows, so Suspicious rows are not shaded.")
        st.dataframe(table, width="stretch")


def label_chart(counts, title):
    data = pd.DataFrame({"Prediction": list(counts), "Records": list(counts.values())})
    bars = alt.Chart(data, title=title).mark_bar(cornerRadiusEnd=4).encode(
        x=alt.X("Records:Q", title="Records"),
        y=alt.Y("Prediction:N", title="Prediction", sort=list(COLOURS)),
        color=alt.Color("Prediction:N", scale=LABEL_SCALE, legend=None),
        tooltip=["Prediction", "Records"])
    text = bars.mark_text(align="left", dx=4, color="#E6E9EF").encode(text="Records:Q")
    return (bars + text).properties(height=160)


# --------------------------------------------------------------- state helpers
def upload_changed():
    """Only an explicit removal should clear an upload. Changing views keeps it."""
    uploaded = st.session_state.upload
    st.session_state.pop("source_error", None)
    if uploaded is None:
        if st.session_state.get("source", {}).get("uploaded"):
            st.session_state.pop("source", None)
    else:
        st.session_state.source = {"name": uploaded.name, "bytes": uploaded.getvalue(),
                                   "uploaded": True}


def load_example(path):
    st.session_state.pop("source", None)
    st.session_state.pop("source_error", None)
    try:
        data = read_project_file(path)
    except OSError:
        st.session_state.source_error = f"Could not open {path}. Choose another example or upload a CSV."
        return
    st.session_state.source = {"name": path, "bytes": data}


def load_demo():
    """Load the seven-row classroom example that fits the chosen model's columns."""
    path = MODELS[st.session_state.model_name]["demo"]
    load_example(path)


def load_real_sample():
    load_example(REAL_SAMPLE)


def go_to(page):
    st.session_state.page = page


def current_analysis():
    """Return (name, table) for the loaded data, or (name, InputError), or None."""
    source = st.session_state.get("source")
    if source is None:
        return None
    try:
        header, rows, predictions = analyze(source["bytes"], st.session_state.model_name)
    except predict_csv.InputError as error:
        return source["name"], error
    return source["name"], results_table(header, rows, predictions)


def demo_buttons(where):
    left, right, _ = st.columns([1.2, 1.6, 2])
    left.button("Load Demo Data", type="primary", on_click=load_demo, key=f"demo_{where}",
                help="The seven-row classroom example (made-up data).")
    right.button("Load real held-out sample (400 records)", on_click=load_real_sample,
                 key=f"sample_{where}",
                 help="Real recorded NSL-KDD records the models never trained on. Needs no labels.")


def show_input_error(name, error):
    # The message names the data row (counting from 1 after the header) and the column.
    if isinstance(error, predict_csv.ModelError):
        st.error(f"The selected model is unavailable. {safe(error)}")
        return
    st.error(f"**{safe(name)} could not be used:** {safe(error)}\n\nNo predictions were made.")
    if str(error).startswith("required column") and len(get_model(st.session_state.model_name).features) > 3:
        st.info("This model needs nine columns. To use a three-column file, choose a "
                "'3 features' model in the sidebar.")


# ---------------------------------------------------------------------- pages
def page_overview():
    st.title("Network Intrusion Detection")
    st.caption("Offline analysis of recorded network connections with a model trained on NSL-KDD.")
    demo_buttons("overview")

    family = MODELS[st.session_state.model_name]["family"]
    try:
        matrix = get_evaluation()["heldout_results"][family]["confusion_matrix"]
        normal_correct, false_alarms = matrix[0]
        missed, caught = matrix[1]
        if not all(isinstance(n, int) and n >= 0 for n in (normal_correct, false_alarms, missed, caught)):
            raise ValueError("invalid confusion matrix")
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        st.info("The saved model evaluation is unavailable. CSV analysis is available below.")
    else:
        st.subheader("Held-out benchmark")
        cards = st.columns(4)
        cards[0].metric("Test records", f"{normal_correct + false_alarms + missed + caught:,}")
        cards[1].metric("Attacks caught", f"{caught:,}")
        cards[2].metric("Attacks missed", f"{missed:,}")
        cards[3].metric("False alarms", f"{false_alarms:,}")
        st.button("Compare model performance", on_click=go_to, args=("Model Performance",))

    analysis = current_analysis()
    if analysis is None:
        st.info("No data loaded yet. Click **Load Demo Data**, or upload a file on **Analyze CSV**.")
        return
    name, table = analysis
    if isinstance(table, predict_csv.InputError):
        show_input_error(name, table)
        return

    st.subheader("Loaded records")
    counts = {label: int((table["prediction"] == label).sum()) for label in COLOURS}
    total = len(table)
    cards = st.columns(4)
    cards[0].metric("Analyzed records", f"{total:,}")
    cards[1].metric("Flagged Suspicious", f"{counts['Suspicious']:,}")
    cards[2].metric("Flagged share", f"{counts['Suspicious'] / total:.1%}")
    cards[3].metric("Normal", f"{counts['Normal']:,}")
    st.altair_chart(label_chart(counts, f"Predictions for {name}"), width="stretch")
    st.caption(f"Data: **{safe(name)}** · Model: **{st.session_state.model_name}**")
    st.button("See the flagged rows →", on_click=go_to, args=("Alerts",), key="to_alerts")


def page_analyze():
    st.title("Analyze CSV")
    model = get_model(st.session_state.model_name)

    with st.expander(f"Expected columns for this model ({len(model.features)})", expanded=True):
        st.dataframe(pd.DataFrame(
            [{"column": c, "meaning": COLUMN_HELP[c][0], "accepted values": COLUMN_HELP[c][1]}
             for c in model.features]), hide_index=True, width="stretch")
        st.caption("Column names are matched after trimming spaces and may be in any order. "
                   "Other columns are allowed and copied unchanged. No label column is needed.")

    st.file_uploader("Upload an unlabeled CSV file", type=["csv"], key="upload",
                     on_change=upload_changed)
    demo_buttons("analyze")

    analysis = current_analysis()
    if analysis is None:
        st.info("Upload a file or load the demo data to see results.")
        return
    name, table = analysis
    if isinstance(table, predict_csv.InputError):
        show_input_error(name, table)
        return
    st.success(f"**{safe(name)}**: {len(table):,} rows checked. Every required value is valid.")

    left, right = st.columns([1, 2])
    choice = left.radio("Show", ["All rows", "Suspicious only", "Normal only"], horizontal=True,
                        key="row_filter")
    search = right.text_input("Search any column", key="search",
                              placeholder="e.g. http, c02, 491")
    shown = table
    if choice != "All rows":
        shown = shown[shown["prediction"] == choice.split()[0]]
    if search.strip():
        hit = shown.apply(lambda col: col.astype(str).str.contains(search.strip(), case=False,
                                                                     regex=False))
        shown = shown[hit.any(axis=1)]
    st.caption(f"Showing {len(shown):,} of {len(table):,} rows")
    show_table(shown)

    left, right = st.columns(2)
    left.download_button("Export all predictions (CSV)", to_csv_bytes(table),
                         file_name="predictions.csv", mime="text/csv", key="export_all")
    right.download_button("Export shown rows (CSV)", to_csv_bytes(shown),
                          file_name="predictions_filtered.csv", mime="text/csv", key="export_shown")


def page_alerts():
    st.title("Alerts")
    analysis = current_analysis()
    if analysis is None:
        st.info("No data loaded yet.")
        demo_buttons("alerts")
        return
    name, table = analysis
    if isinstance(table, predict_csv.InputError):
        show_input_error(name, table)
        return

    model = get_model(st.session_state.model_name)
    alerts = table[table["prediction"] == "Suspicious"]
    st.metric("Rows flagged Suspicious", f"{len(alerts):,} of {len(table):,}")
    if alerts.empty:
        st.success("No rows were flagged Suspicious.")
        return

    inputs = feature_column_names(table, model.features)
    # A label column such as connection_id or record_id (a name that is "id" or ends in "_id").
    id_column = next((c for c in table.columns if c not in inputs
                      and re.fullmatch(r"(.*_)?id", c.strip().lower())), None)
    other = [c for c in table.columns if c not in inputs and c not in (id_column, "prediction")]

    columns = st.columns(3)
    for i, (row_number, row) in enumerate(alerts.head(MAX_ALERT_CARDS).iterrows()):
        with columns[i % 3].container(border=True):
            title = f"Data row {row_number}" + (f" · {safe(row[id_column])}" if id_column else "")
            st.markdown(f"**:orange[Suspicious]** · {title}")
            st.dataframe(pd.DataFrame({"measurement": [c.strip() for c in inputs + other],
                                       "value": [row[c] for c in inputs + other]}),
                         hide_index=True, width="stretch")
    if len(alerts) > MAX_ALERT_CARDS:
        st.caption(f"Showing the first {MAX_ALERT_CARDS} alerts as cards. All {len(alerts)} are below.")
    st.subheader("All flagged rows")
    st.dataframe(alerts, width="stretch")
    st.download_button("Export alerts (CSV)", to_csv_bytes(alerts), file_name="alerts.csv",
                       mime="text/csv", key="export_alerts")


def page_performance():
    st.title("Model Performance")
    try:
        show_performance(get_evaluation())
    except (OSError, KeyError, ValueError, TypeError, IndexError):
        st.error("The saved model evaluation is missing or invalid. "
                 "See README.md for the steps to run train_compare.py.")


def show_performance(evaluation):
    results = evaluation["heldout_results"]
    selected = evaluation["selected_family"]
    validation = evaluation["chosen_on_validation"]
    counts = evaluation["split"]["counts"]

    st.markdown(
        f"Measured on **{counts['heldout']['total']:,} held-out records** "
        f"({counts['heldout']['Suspicious']:,} attacks) that no model trained on. Settings were "
        f"chosen with grouped 5-fold cross-validation on the {counts['training']['total']:,} "
        "training records only. **Suspicious** is the class we try to detect.")

    order = ["baseline", "dt_3", "rf_3", "dt_ext", "rf_ext"]
    comparison = pd.DataFrame([{
        "model": results[f]["name"] + ("  ★ selected" if f == selected else ""),
        "inputs": len(results[f].get("features", [])),   # 0 for the baseline: it ignores the data
        "validation F1 (mean of 5 folds)": validation[f]["f1"] if f in validation else None,
        "held-out precision": results[f]["precision"],
        "held-out recall": results[f]["recall"],
        "held-out F1": results[f]["f1"],
        "false alarms": results[f]["false_positives"],
        "missed attacks": results[f]["false_negatives"],
    } for f in order])
    st.subheader("Held-out comparison")
    st.dataframe(comparison, hide_index=True, width="stretch", column_config={
        c: st.column_config.NumberColumn(format="%.3f") for c in comparison.columns
        if "F1" in c or "precision" in c or "recall" in c})
    st.caption("★ selected = best mean validation F1, chosen before the held-out set was scored. "
               "Precision: share of Suspicious calls that were real attacks. Recall: share of attacks "
               "caught. F1 combines both. False alarm = Normal record flagged Suspicious; missed attack = "
               "attack labelled Normal.")

    dt3, best = results["dt_3"], results[selected]
    summary = (f"The selected model ({best['name']}) had the best cross-validation F1 "
               f"({validation[selected]['f1']:.3f}). On the held-out set its recall is "
               f"{best['recall']:.3f} (original tree {dt3['recall']:.3f}), with "
               f"{best['false_positives']:,} false alarms (original {dt3['false_positives']:,}) and "
               f"F1 {best['f1']:.3f} (original {dt3['f1']:.3f}).")
    if best["f1"] < dt3["f1"]:
        st.warning(f"**Honest result:** {summary} The improvement seen in validation did not "
                   "carry over to the held-out set.")
    else:
        st.success(f"**Result:** {summary}")

    metrics = pd.DataFrame([{"model": results[f]["name"], "metric": m, "value": results[f][m.lower()]}
                            for f in order for m in ("Precision", "Recall", "F1")])
    chart = alt.Chart(metrics, title="Held-out precision, recall and F1").mark_bar().encode(
        x=alt.X("value:Q", title="Score (0 to 1)", scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("model:N", title=None, sort=[results[f]["name"] for f in order]),
        yOffset="metric:N",
        color=alt.Color("metric:N", title="Metric",
                        scale=alt.Scale(range=["#4C9AFF", "#F28C38", "#9BE564"])),
        tooltip=["model", "metric", alt.Tooltip("value:Q", format=".3f")]).properties(height=330)
    st.altair_chart(chart, width="stretch")

    st.subheader("Confusion matrix")
    names = {results[f]["name"]: f for f in order}
    default = MODELS[st.session_state.model_name]["family"]
    pick = st.selectbox("Model", list(names), index=list(names.values()).index(default),
                        key="cm_model")
    family = names[pick]
    matrix = results[family]["confusion_matrix"]
    cells = pd.DataFrame([{"true label": t, "predicted label": p, "records": matrix[i][j],
                           "meaning": ["correct Normal", "false alarm", "missed attack",
                                       "caught attack"][2 * i + j]}
                          for i, t in enumerate(COLOURS) for j, p in enumerate(COLOURS)])
    heat = alt.Chart(cells).mark_rect().encode(
        x=alt.X("predicted label:N", title="Predicted label", sort=list(COLOURS)),
        y=alt.Y("true label:N", title="True label", sort=list(COLOURS)),
        color=alt.Color("records:Q", title="Records", scale=alt.Scale(scheme="blues", type="symlog")),
        tooltip=["true label", "predicted label", "records", "meaning"])
    labels = alt.Chart(cells).mark_text(fontSize=16, fontWeight="bold").encode(
        x=alt.X("predicted label:N", sort=list(COLOURS)), y=alt.Y("true label:N", sort=list(COLOURS)),
        text=alt.Text("records:Q", format=","), color=alt.value("#E6E9EF"))
    left, right = st.columns([3, 2])
    left.altair_chart((heat + labels).properties(height=260), width="stretch")
    with right:
        st.metric("Caught attacks", f"{matrix[1][1]:,}")
        st.metric("Missed attacks", f"{matrix[1][0]:,}")
        st.metric("False alarms", f"{matrix[0][1]:,}")

    st.subheader("What the model missed, in plain language")
    missed = results[family]["missed_by_attack_type"]
    total_missed = sum(m["missed"] for m in missed)
    for m in missed[:4]:
        explanation = ATTACK_EXPLANATIONS.get(m["attack_type"], "another attack type in NSL-KDD.")
        st.markdown(f"- **{m['attack_type']}**: missed {m['missed']:,} of {m['of']:,}. "
                    f"This attack is {explanation}")
    st.caption("These lines say what each attack is, not why the model missed it. "
               "This project did not test why.")
    if missed:
        top = sum(m["missed"] for m in missed[:4])
        listed = min(4, len(missed))
        st.caption(f"The {listed} type{'s' if listed > 1 else ''} above account for {top:,} of the "
                   f"{total_missed:,} missed attacks.")
    alarms = results[family]["false_alarms_by_service"]
    if alarms:
        a = alarms[0]
        st.markdown(f"**Biggest source of false alarms:** `{a['service']}` "
                    f"({SERVICE_EXPLANATIONS.get(a['service'], 'a network service')}), with "
                    f"{a['false_alarms']:,} of {results[family]['false_positives']:,} false alarms.")
        if a["service"] in ("eco_i", "ecr_i"):
            st.caption("In the whole KDDTrain+ file only about 9% of ping records (eco_i, ecr_i) "
                       "are normal, and the split put 686 of those 687 normal pings in the "
                       "held-out set, so training had just 1 normal ping among 6,977. We did not "
                       "test whether that is why these pings were flagged.")
    st.caption("This project used only a few basic fields per connection. Other information, "
               "such as login details or many connections viewed together, was not tried, so "
               "we cannot say whether it would catch more of these attacks.")

    st.button("Explore attack statistics", on_click=go_to, args=("Attack Statistics",))


@st.cache_data
def heldout_attack_counts(family, modified):
    records = pd.read_csv(HELDOUT_PATH, usecols=["true_label", "attack_type", family])
    if (records.empty or not records["true_label"].isin(predict_csv.LABELS).all()
            or not records[family].isin(predict_csv.LABELS).all()):
        raise ValueError("invalid held-out labels")
    attacks = records.loc[records["true_label"] == "Suspicious"].copy()
    if attacks.empty or attacks["attack_type"].isna().any():
        raise ValueError("missing attack types")
    attacks["Detected"] = attacks[family] == "Suspicious"
    counts = attacks.groupby("attack_type", as_index=False).agg(
        Total=("Detected", "size"), Detected=("Detected", "sum")
    )
    counts["Missed"] = counts["Total"] - counts["Detected"]
    counts["Recall"] = counts["Detected"] / counts["Total"]
    return counts.sort_values(["Total", "attack_type"], ascending=[False, True])


def page_attack_statistics():
    st.title("Attack Statistics")
    st.caption("Categories come from the labeled NSL-KDD test records. "
               "The selected model predicts Normal or Suspicious for each record.")
    model_name = st.session_state.model_name
    st.write(model_name)
    try:
        counts = heldout_attack_counts(MODELS[model_name]["family"], os.stat(HELDOUT_PATH).st_mtime_ns)
    except (OSError, ValueError, KeyError):
        st.error("The saved held-out predictions are unavailable. See README.md for evaluation steps.")
        return

    cards = st.columns(4)
    cards[0].metric("Attack types", f"{len(counts):,}")
    cards[1].metric("Labeled attacks", f"{counts['Total'].sum():,}")
    cards[2].metric("Detected", f"{counts['Detected'].sum():,}")
    cards[3].metric("Missed", f"{counts['Missed'].sum():,}")

    chart_data = counts.head(12).melt(
        id_vars="attack_type", value_vars=["Detected", "Missed"],
        var_name="Outcome", value_name="Records"
    )
    chart = alt.Chart(chart_data, title="Most common attack types in the test set").mark_bar().encode(
        x=alt.X("Records:Q", stack="zero"),
        y=alt.Y("attack_type:N", title="Known attack type", sort=counts["attack_type"].head(12).tolist()),
        color=alt.Color("Outcome:N", scale=alt.Scale(
            domain=["Detected", "Missed"], range=["#4C9AFF", "#F28C38"])),
        tooltip=[alt.Tooltip("attack_type:N", title="Attack type"), "Outcome", "Records"]
    ).properties(height=310)
    st.altair_chart(chart, width="stretch")
    st.dataframe(counts.rename(columns={"attack_type": "Attack type"}), hide_index=True,
                 width="stretch",
                 column_config={"Recall": st.column_config.NumberColumn(format="percent")})


def page_about():
    st.title("About the Model")
    st.caption("An offline classroom project for analyzing recorded network connections.")
    cards = st.columns(3)
    with cards[0].container(border=True):
        st.subheader("1. Prepare")
        st.write("Read the raw dataset and turn each connection into a set of input columns.")
    with cards[1].container(border=True):
        st.subheader("2. Train and test")
        st.write("Train on labeled records and measure false alarms and missed attacks on held-out data.")
    with cards[2].container(border=True):
        st.subheader("3. Predict")
        st.write("Validate an uploaded CSV and label each record Normal or Suspicious.")

    model = get_model(st.session_state.model_name)
    st.subheader("Inputs for the selected model")
    st.dataframe(pd.DataFrame([{"Column": feature, "Meaning": COLUMN_HELP[feature][0]}
                               for feature in model.features]), hide_index=True, width="stretch")
    st.subheader("Dataset and limits")
    with st.container(border=True):
        st.markdown(
            "**Source:** NSL-KDD `KDDTrain+.txt` (125,973 records), Canadian Institute for "
            "Cybersecurity, University of New Brunswick. Citation: Tavallaee et al., \"A Detailed "
            "Analysis of the KDD CUP 99 Data Set\", IEEE CISDA 2009.\n\n"
            "**Limits:** 1998 simulated military traffic, not today's networks. The held-out set is "
            "94% Normal and contains attack patterns rarer than in training. These results come from "
            "one dataset and one split. This is a learning project, not a security product.")


# ----------------------------------------------------------------------- main
def main():
    st.set_page_config(page_title="Network Intrusion Detection", layout="wide")
    st.markdown("""<style>
        [data-testid="stMetric"] {background: #1A1F2B; border: 1px solid #2B3242;
            border-radius: 10px; padding: 14px 16px;}
        [data-testid="stMetricValue"] {font-size: 1.9rem;}
        </style>""", unsafe_allow_html=True)

    st.session_state.setdefault("page", PAGES[0])
    st.session_state.setdefault("model_name", DEFAULT_MODEL)
    with st.sidebar:
        st.header("🛡️ NIDS Dashboard")
        st.radio("View", PAGES, key="page")
        st.divider()
        st.selectbox("Model", list(MODELS), key="model_name",
                     help="The 3-feature models accept the original three-column CSV. "
                          "The 9-feature models also need protocol_type, service, flag, land, "
                          "wrong_fragment and urgent.")
        try:
            evaluation = get_evaluation()
            family = MODELS[st.session_state.model_name]["family"]
            res = evaluation["heldout_results"][family]
            note = " · ★ selected on validation" if family == evaluation["selected_family"] else ""
            st.caption(f"Held-out: precision {res['precision']:.2f}, recall {res['recall']:.2f}, "
                       f"F1 {res['f1']:.2f}{note}")
        except (OSError, KeyError, ValueError, TypeError, IndexError):
            st.caption("Run train_compare.py to create artifacts/stage6/evaluation.json.")
        source = st.session_state.get("source")
        st.caption(f"Data: {safe(source['name']) if source else 'none loaded'}")
        st.divider()
        st.caption("Offline learning project. Data stays on this computer.")

    if st.session_state.get("source_error"):
        st.error(safe(st.session_state.source_error))
    pages = {"Overview": page_overview, "Analyze CSV": page_analyze, "Alerts": page_alerts,
             "Attack Statistics": page_attack_statistics, "Model Performance": page_performance,
             "About the Model": page_about}
    try:
        pages[st.session_state.page]()
    except predict_csv.ModelError as error:
        st.error(f"The model could not be loaded. {safe(error)}")


main()
