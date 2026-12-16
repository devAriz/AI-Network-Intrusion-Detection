r"""Stage 4: label each row of an unlabeled CSV as Normal or Suspicious.

How to run (from the project folder):
    .\.venv312\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv

Input:  a CSV with the columns duration_seconds, bytes_sent and bytes_received
        (any order, extra columns allowed, no label needed).
Output: a copy of every input row, in the same order, with one extra column,
        `prediction`, holding Normal or Suspicious.

The default model is the decision tree saved by Stage 3 (artifacts/stage3/model.joblib).
Stage 6 models (artifacts/stage6/*.joblib) can be chosen with --model. They carry
their own list of input columns; the extended ones also need protocol_type,
service, flag, land, wrong_fragment and urgent (see README).
Use data\example_ml_training.csv for the compact and expanded models in artifacts\ml_v1.
Only load model files you created yourself: joblib files can run code when loaded.
"""

import argparse
import csv
import math
import os
import re
import sys
import tempfile

from ml_features import CATEGORIES, COMPACT, FULL, KINDS

# The order the tree was trained in (see train_model.py). Values are passed in
# exactly this order no matter how the input columns are arranged.
FEATURES = ["duration_seconds", "bytes_sent", "bytes_received"]
LABELS = ["Normal", "Suspicious"]
OUTPUT_COLUMN = "prediction"
DEFAULT_MODEL = os.path.join("artifacts", "stage3", "model.joblib")

# Accepted number formats. [0-9] (not \d) so only ordinary digits count.
# Duration: a whole or decimal number of seconds, e.g. 0, 2, 0.5, .25, 3.
# Bytes:    a whole number, e.g. 0 or 491.
# Neither allows a sign, exponent (1e3), inf, nan or thousands separators.
DURATION_PATTERN = re.compile(r"[0-9]+(\.[0-9]*)?|\.[0-9]+")
BYTES_PATTERN = re.compile(r"[0-9]+")
# Check the decimal text before conversion. Even 1.00000000000000001 is above 1.
RATE_PATTERN = re.compile(r"0+(\.[0-9]*)?|\.[0-9]+|0*1(\.0*)?")

# scikit-learn trees work in 32-bit floats; larger values cannot be compared safely.
LARGEST_VALUE = 3.4028234663852886e38  # maximum finite float32

# Keep the original bundle format limited to its historical nine columns.
COLUMN_KINDS = {field: KINDS[field] for field in
                [*FEATURES, *CATEGORIES, "land", "wrong_fragment", "urgent"]}
BUNDLE_FORMAT = "nids-model-1"
ML_FORMAT = "nids-ml-2"
ML_INPUTS = {"ml_compact": COMPACT, "ml_full": FULL}
PREDICTION_BATCH_SIZE = 2048


class InputError(Exception):
    """A problem with the user's input that we explain and stop on."""


class ModelError(InputError):
    """The saved model is unavailable or incompatible, even if the CSV is valid."""


class LoadedModel:
    """A fitted model plus the input columns it needs, in its training order."""

    def __init__(self, estimator, features, categories=None, name="Stage 3 decision tree",
                 is_bundle=False, model_id=None, threshold=None):
        self.estimator = estimator
        self.features = list(features)
        self.categories = categories or {}   # column -> list of values seen in training
        self.name = name
        self.is_bundle = is_bundle           # True for models trained on named tables
        self.id = model_id
        self.threshold = threshold

    def predict(self, values):
        if not self.is_bundle:
            # The original Stage 3 path: a plain number array, exactly as in Stage 4.
            import numpy as np
            return [str(p) for p in self.estimator.predict(np.array(values, dtype=np.float64))]
        # Pipelines pick columns by name, so give them a named table.
        import pandas as pd
        if self.threshold is None:
            table = pd.DataFrame(values, columns=self.features)
            return [str(p) for p in self.estimator.predict(table)]

        # Encoding 40 inputs can make a much wider table. Bound its size even on
        # a 100,000-line upload, keeping the original order across batches.
        import numpy as np
        predictions = []
        for start in range(0, len(values), PREDICTION_BATCH_SIZE):
            batch = pd.DataFrame(values[start:start + PREDICTION_BATCH_SIZE], columns=self.features)
            scores = np.asarray(self.estimator.predict_proba(batch))
            if (scores.shape != (len(batch), 2) or not np.isfinite(scores).all()
                    or (scores < 0).any() or (scores > 1).any()
                    or not np.allclose(scores.sum(axis=1), 1)):
                raise ModelError("the model returned invalid class probabilities.")
            # The saved class order is checked during loading. Ties count as Suspicious.
            predictions.extend(np.where(scores[:, 1] >= self.threshold, "Suspicious", "Normal").tolist())
        return predictions


def find_feature_columns(header, features=FEATURES):
    """Map each feature name to its column position, after trimming spaces."""
    trimmed = [name.strip() for name in header]

    if any(name.lower() == OUTPUT_COLUMN for name in trimmed):
        raise InputError(f"the input already has a '{OUTPUT_COLUMN}' column. "
                         "Remove or rename it so the new predictions don't get mixed up with it.")

    # Preserve the historical CSV rules for unused extra columns on 3/9-input files.
    if list(features) in ML_INPUTS.values():
        seen = set()
        for index, name in enumerate(trimmed, start=1):
            if not name:
                raise InputError(f"column {index} has an empty name.")
            if name in seen:
                raise InputError(f"column '{name}' appears {trimmed.count(name)} times. "
                                 "Give each column a distinct name.")
            seen.add(name)

    positions = {}
    for feature in features:
        matches = [i for i, name in enumerate(trimmed) if name == feature]
        if not matches:
            raise InputError(f"required column '{feature}' is missing. "
                             f"Columns found: {', '.join(trimmed)}")
        if len(matches) > 1:
            columns = ", ".join(str(i + 1) for i in matches)
            raise InputError(f"column '{feature}' appears {len(matches)} times "
                             f"(columns {columns}), so it is unclear which one to use.")
        positions[feature] = matches[0]
    return positions


def parse_value(text, feature, row_number, categories=None):
    """Turn one cell into a float (or a known text value), or explain what is wrong."""
    value = text.strip()
    where = f"data row {row_number}, column '{feature}'"
    if value == "":
        raise InputError(f"{where} is empty.")

    kind = KINDS[feature]
    if kind == "category":
        allowed = (categories or {}).get(feature, [])
        if value not in allowed:
            shown = ", ".join(allowed)
            raise InputError(f"{where} has {text!r}, which this model did not see in training. "
                             f"Expected one of: {shown}.")
        return value
    if kind == "zero_or_one":
        if value not in ("0", "1"):
            raise InputError(f"{where} has {text!r}. It must be 0 or 1.")
        return float(value)
    if kind == "su":
        if value not in ("0", "1", "2"):
            raise InputError(f"{where} has {text!r}. It must be 0, 1 or 2.")
        return float(value)
    if kind == "rate":
        if not RATE_PATTERN.fullmatch(value):
            raise InputError(f"{where} has {text!r}. Rates must be between 0 and 1, including both.")
        return float(value)
    if kind == "duration":
        if not DURATION_PATTERN.fullmatch(value):
            raise InputError(f"{where} has {text!r}. Duration must be a nonnegative "
                             "number of seconds, such as 0, 2 or 0.5.")
    elif not BYTES_PATTERN.fullmatch(value):
        noun = "Byte counts" if feature.startswith("bytes_") else "Counts"
        raise InputError(f"{where} has {text!r}. {noun} must be nonnegative "
                         "whole numbers, such as 0 or 491.")

    try:
        number = float(value)
    except OverflowError:            # a whole number too long to fit in a float
        number = math.inf
    if not math.isfinite(number) or number > LARGEST_VALUE:
        raise InputError(f"{where} has {text!r}, which is too large for the model.")
    return number


def read_rows(text_file, features=FEATURES, categories=None):
    """Check every row of an open CSV text file.

    Return (header, rows, values). Rows are kept exactly as read; values holds the
    model inputs in `features` order. The dashboards call this directly on an
    uploaded file, so every tool applies the same rules and error messages.
    """
    reader = csv.reader(text_file, strict=True)
    try:
        header = next(reader, None)
        if header is None:
            raise InputError("the file is empty (no header row).")
        if any("\x00" in name for name in header):
            raise InputError("the header contains a null character. Save the file as 'CSV UTF-8'.")
        positions = find_feature_columns(header, features)
        # Many columns repeat the same few values (e.g. rates and binary flags).
        # Share their exact text and checked values only within this one file.
        columns = [(name, positions[name], {}) for name in features]

        rows, values = [], []
        row_number = 0
        for row in reader:
            # A completely blank line (often left at the end by text editors)
            # is not a record, so skip it without counting it.
            if row == []:
                continue
            row_number += 1
            if len(row) != len(header):
                raise InputError(f"data row {row_number} has {len(row)} fields, "
                                 f"but the header has {len(header)}.")
            if any("\x00" in cell for cell in row):
                raise InputError(f"data row {row_number} contains a null character. "
                                 "Save the file as 'CSV UTF-8'.")
            checked = []
            for name, position, cache in columns:
                text = row[position]
                if text in cache:
                    row[position], value = cache[text]
                else:
                    value = parse_value(text, name, row_number, categories)
                    if len(cache) < 256 and len(text) <= 32:
                        cache[text] = (text, value)
                checked.append(value)
            values.append(checked)
            rows.append(row)
    except csv.Error as error:
        raise InputError(f"the file is not valid CSV near line {reader.line_num}: {error}")

    if not rows:
        raise InputError("the file has a header but no data rows.")
    return header, rows, values


def decode_upload(data):
    """Decode a dashboard upload the same way as a file opened by the CLI."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("the file is not valid UTF-8 text. Save it as 'CSV UTF-8'.") from None


def read_input(input_path, features=FEATURES, categories=None):
    """Open a CSV file from disk and check it with read_rows."""
    try:
        # utf-8-sig also accepts files saved by Excel, which start with a hidden BOM mark.
        with open(input_path, newline="", encoding="utf-8-sig") as f:
            return read_rows(f, features, categories)
    except UnicodeDecodeError:
        raise InputError("the file is not valid UTF-8 text. Save it as 'CSV UTF-8'.") from None
    except OSError as error:
        raise InputError(f"could not read the input file '{input_path}' ({error}).") from error


def predict(model, values):
    """Return one 'Normal' or 'Suspicious' string per row of model inputs."""
    try:
        predictions = list(model.predict(values))
    except ModelError:
        raise
    except Exception as error:
        raise ModelError(f"the model could not make predictions ({type(error).__name__}: {error}).") from error
    if len(predictions) != len(values) or any(label not in LABELS for label in predictions):
        raise ModelError("the model did not return one valid prediction per data row.")
    return predictions


def load_model(model_path):
    """Load a model file once and check it is the kind of model we expect.

    The original tree, Stage 6 bundles and thresholded ML bundles have distinct
    input and prediction rules. Only load trusted, locally produced files.
    """
    if not os.path.isfile(model_path):
        raise ModelError(f"could not find the model file '{model_path}'. "
                         "Check the path and the training steps in README.md.")
    try:
        import joblib
        loaded = joblib.load(model_path)
    except Exception as error:   # corrupt file, wrong file type, library version mismatch...
        raise ModelError(f"could not load the model file '{model_path}' "
                         f"({type(error).__name__}: {error}).") from error
    try:
        return validate_model(loaded, model_path)
    except (TypeError, ValueError, AttributeError) as error:
        raise ModelError(f"'{model_path}' has unreadable model metadata ({error}).") from error


def validate_ml_pipeline(model, model_path):
    """Match metadata to the actual fitted columns, categories and score order."""
    from sklearn.compose import ColumnTransformer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder
    from sklearn.utils.validation import check_is_fitted

    pipeline = model.estimator
    if (not isinstance(pipeline, Pipeline) or list(pipeline.named_steps) != ["encode", "model"]
            or not callable(getattr(pipeline, "predict_proba", None))):
        raise ModelError(f"'{model_path}' needs a fitted encoding and probability pipeline.")
    encode, classifier = pipeline.steps[0][1], pipeline.steps[1][1]
    if not isinstance(encode, ColumnTransformer):
        raise ModelError(f"'{model_path}' needs a fitted column transformer.")
    try:
        check_is_fitted(encode)
        check_is_fitted(classifier)
    except (TypeError, ValueError, AttributeError) as error:
        raise ModelError(f"'{model_path}' has an unfitted pipeline.") from error
    if list(getattr(encode, "feature_names_in_", [])) != model.features:
        raise ModelError(f"'{model_path}' has missing or reordered fitted columns.")
    if list(classifier.classes_) != LABELS:
        raise ModelError(f"'{model_path}' must score classes in this order: {LABELS}.")

    numbers = [name for name in model.features if name not in CATEGORIES]
    inputs = [(name, list(columns)) for name, _, columns in encode.transformers_]
    if inputs != [("text", CATEGORIES), ("numbers", numbers)]:
        raise ModelError(f"'{model_path}' has missing or reordered encoder inputs.")
    text = encode.named_transformers_["text"]
    if (not isinstance(text, OneHotEncoder)
            or list(getattr(text, "feature_names_in_", [])) != CATEGORIES
            or len(getattr(text, "categories_", [])) != len(CATEGORIES)):
        raise ModelError(f"'{model_path}' needs one fitted encoder for {CATEGORIES}.")
    for column, learned in zip(CATEGORIES, text.categories_):
        if list(learned) != list(model.categories[column]):
            raise ModelError(f"'{model_path}' lists categories for '{column}' that differ from training.")


def validate_model(loaded, model_path):
    """Check the saved input names and allowed values before using a fitted model."""
    if isinstance(loaded, dict):
        upgraded = loaded.get("format") == ML_FORMAT
        if not upgraded and loaded.get("format") != BUNDLE_FORMAT:
            raise ModelError(f"'{model_path}' has an unknown model format.")
        features = loaded.get("features")
        kinds = KINDS if upgraded else COLUMN_KINDS
        if (not isinstance(features, (list, tuple)) or not features
                or not all(isinstance(f, str) and f in kinds for f in features)
                or len(set(features)) != len(features)):
            raise ModelError(f"'{model_path}' must list distinct, known input columns.")
        model_id = threshold = None
        if upgraded:
            model_id, name, threshold = loaded.get("id"), loaded.get("name"), loaded.get("threshold")
            if not isinstance(model_id, str) or features != ML_INPUTS.get(model_id):
                raise ModelError(f"'{model_path}' has an invalid model ID or feature order.")
            if not isinstance(name, str) or not name.strip() or name != name.strip():
                raise ModelError(f"'{model_path}' needs a nonempty model name.")
            if not isinstance(threshold, float) or not 0 <= threshold <= 1:
                raise ModelError(f"'{model_path}' needs a finite threshold between 0 and 1.")
        categories = loaded.get("categories", {})
        required = {f for f in features if kinds[f] == "category"}
        if not isinstance(categories, dict) or set(categories) != required:
            raise ModelError(f"'{model_path}' has missing or unexpected category lists.")
        for column, allowed in categories.items():
            if (not isinstance(allowed, (list, tuple)) or not allowed
                    or not all(isinstance(v, str) and v.strip() == v and v for v in allowed)
                    or len(set(allowed)) != len(allowed)):
                raise ModelError(f"'{model_path}' lists invalid categories for '{column}'.")
        model = LoadedModel(loaded.get("estimator"), features, categories,
                            loaded.get("name", str(model_path)), is_bundle=True,
                            model_id=model_id, threshold=threshold)
    else:
        model = LoadedModel(loaded, FEATURES)

    if not callable(getattr(model.estimator, "predict", None)):
        raise ModelError(f"'{model_path}' is missing a fitted estimator.")
    if getattr(model.estimator, "n_features_in_", None) != len(model.features):
        raise ModelError(f"'{model_path}' does not expect the {len(model.features)} inputs {model.features}.")
    names = getattr(model.estimator, "feature_names_in_", None)
    if names is not None and list(names) != model.features:
        raise ModelError(f"'{model_path}' lists inputs in a different order from its estimator.")
    if sorted(str(c) for c in getattr(model.estimator, "classes_", [])) != LABELS:
        raise ModelError(f"'{model_path}' does not predict exactly {LABELS}.")
    if model.id is not None:
        validate_ml_pipeline(model, model_path)
    return model


def same_file(path_a, path_b):
    """True if both paths name the same file (also catches different spellings)."""
    if os.path.exists(path_a) and os.path.exists(path_b):
        return os.path.samefile(path_a, path_b)
    return os.path.normcase(os.path.abspath(path_a)) == os.path.normcase(os.path.abspath(path_b))


def write_predictions(stream, header, rows, predictions):
    """Use the same CSV format for the command line and the API downloads."""
    if len(rows) != len(predictions):
        raise ModelError("the number of predictions does not match the number of rows.")
    writer = csv.writer(stream)
    writer.writerow([*header, OUTPUT_COLUMN])
    for row, label in zip(rows, predictions):
        writer.writerow([*row, label])


def write_output(output_path, header, rows, predictions):
    """Write to a temporary file first, then swap it in.

    If anything fails halfway, the temporary file is deleted and any earlier
    output file at output_path is left exactly as it was.
    """
    folder = os.path.dirname(os.path.abspath(output_path))
    handle, temp_path = tempfile.mkstemp(prefix=".predict_", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "w", newline="", encoding="utf-8") as f:
            write_predictions(f, header, rows, predictions)
        os.replace(temp_path, output_path)
    except BaseException:
        # Clean up, but never let a cleanup problem (e.g. a OneDrive lock) hide the real error.
        try:
            os.remove(temp_path)
        except OSError:
            pass
        raise


def main():
    parser = argparse.ArgumentParser(description="Predict Normal/Suspicious for each CSV row.")
    parser.add_argument("input_csv", help=r"unlabeled CSV, e.g. data\example_unlabeled.csv")
    parser.add_argument("output_csv", help="where to write the predictions, e.g. predictions.csv")
    parser.add_argument("--model", default=DEFAULT_MODEL,
                        help=f"fitted model to use (default {DEFAULT_MODEL})")
    args = parser.parse_args()

    try:
        if not os.path.isfile(args.input_csv):
            raise InputError(f"could not find the input file '{args.input_csv}'.")
        if same_file(args.input_csv, args.output_csv):
            raise InputError("the output path is the same file as the input. "
                             "Choose a different output name so the input is not overwritten.")
        if same_file(args.model, args.output_csv):
            raise InputError("the output path is the model file. "
                             "Choose a different output name so the model is not overwritten.")
        output_folder = os.path.dirname(os.path.abspath(args.output_csv))
        if not os.path.isdir(output_folder):
            raise InputError(f"the output folder '{output_folder}' does not exist.")

        # Check every row before predicting anything, so a bad row never
        # produces a half-finished output file.
        model = load_model(args.model)
        header, rows, values = read_input(args.input_csv, model.features, model.categories)
        predictions = predict(model, values)
        write_output(args.output_csv, header, rows, predictions)
    except InputError as error:
        print(f"ERROR: {error}")
        print("No predictions were written.")
        sys.exit(1)
    except OSError as error:
        print(f"ERROR: could not read or write a file ({error}).")
        print("No predictions were written.")
        sys.exit(1)

    print(f"Output: {args.output_csv}")
    print(f"Records: {len(rows)}")
    for label in LABELS:
        print(f"  - {label}: {predictions.count(label)}")


if __name__ == "__main__":
    main()
