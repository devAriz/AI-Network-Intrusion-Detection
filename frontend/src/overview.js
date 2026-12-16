// The three original datasets and four models remain in the verified overview.json.
// ml.json adds a separate wide example with saved predictions from all six models.
// Nothing in the frontend runs a model.
import data from "./data/overview.json" with { type: "json" };
import { ANALYSIS_MODELS, EXPANDED_SAMPLE, UPGRADED_HELP, UPGRADED_LABELS } from "./mlCatalog.js";

const datasets = { ...data.datasets, expanded: EXPANDED_SAMPLE };

export const MODELS = data.models;
export const DEFAULT_MODEL_ID = data.default_model;
export const DEFAULT_DATASET_ID = data.default_dataset;
export const HELDOUT_SET = data.heldout_set;
export const BENCHMARK = data.benchmark;
// Caught attacks by known attack type on the held-out set, for every model (Attack Statistics).
export const ATTACK_STATS = data.attack_stats;
export const LABELS = ["Normal", "Suspicious"];

// The files in the order the Dataset menu lists them.
export const DATASETS = [
  {
    id: "demo_3",
    name: "Classroom demo, 3 columns",
    origin: "Made-up demo data",
    description: "7 classroom records",
  },
  {
    id: "demo_9",
    name: "Classroom demo, 9 columns",
    origin: "Made-up demo data",
    description: "Same 7 rows with extra inputs",
  },
  {
    id: "sample",
    name: "Held-out sample, 400 real records",
    origin: "NSL-KDD sample",
    description: "Unseen in training, labels hidden",
  },
  {
    id: "expanded",
    name: "Expanded sample, 40 columns",
    origin: "400 NSL-KDD records",
    description: "Same sample with all 40 measurements",
  },
];

// Short, readable names for the CSV columns. The raw column name is shown on hover.
const OVERVIEW_LABELS = {
  duration_seconds: "Duration (s)",
  bytes_sent: "Bytes sent",
  bytes_received: "Bytes received",
  protocol_type: "Protocol",
  service: "Service",
  flag: "Flag",
  land: "Land",
  wrong_fragment: "Wrong fragments",
  urgent: "Urgent",
};
// Keep the order and scope of columns on the original Overview unchanged.
export const MEASUREMENTS = Object.keys(OVERVIEW_LABELS);
export const COLUMN_LABELS = { ...UPGRADED_LABELS, ...OVERVIEW_LABELS };

// What each input column means and what predict_csv.py accepts in it.
export const COLUMN_HELP = {
  ...UPGRADED_HELP,
  duration_seconds: ["how long the connection lasted, in seconds", "a number of 0 or more, e.g. 0, 2, 0.5"],
  bytes_sent: ["bytes from the side that started the connection", "a whole number of 0 or more"],
  bytes_received: ["bytes that came back", "a whole number of 0 or more"],
  protocol_type: ["network protocol", "tcp, udp or icmp"],
  service: ["service on the destination", "an NSL-KDD service name, e.g. http, ftp_data, private"],
  flag: ["connection status", "an NSL-KDD flag, e.g. SF (normal), S0 (no reply), REJ (refused)"],
  land: ["same host and port at both ends?", "0 or 1"],
  wrong_fragment: ["number of wrong fragments", "a whole number of 0 or more"],
  urgent: ["number of urgent packets", "a whole number of 0 or more"],
};
export const NUMERIC_COLUMNS = new Set(Object.keys(COLUMN_LABELS)
  .filter((name) => !["protocol_type", "service", "flag"].includes(name)));

export function getModel(id) {
  return ANALYSIS_MODELS.find((model) => model.id === id) ?? MODELS.find((m) => m.id === DEFAULT_MODEL_ID);
}

export function getDatasetInfo(id) {
  return DATASETS.find((dataset) => dataset.id === id) ?? DATASETS[0];
}

export function overviewModels(datasetId) {
  return datasetId === "expanded" ? ANALYSIS_MODELS : MODELS;
}

// The records of one file. They never depend on the model, so a record keeps its row
// number, values and position in the field whichever model is chosen.
const recordCache = new Map();
export function getFile(datasetId) {
  if (recordCache.has(datasetId)) return recordCache.get(datasetId);
  const dataset = datasets[datasetId];
  // Header names are trimmed, as predict_csv.py does, so " bytes_sent " still matches.
  const header = dataset.header.map((name) => name.trim());
  const idIndex = header.indexOf(dataset.id_column);
  const noteIndex = header.indexOf("note");
  const file = {
    id: datasetId,
    path: dataset.file,
    fileName: dataset.file.split("/").pop(),
    kind: dataset.kind,
    columns: datasetId === "expanded"
      ? header.filter((name) => Object.hasOwn(COLUMN_LABELS, name))
      : MEASUREMENTS.filter((name) => header.includes(name)),
    hasIds: idIndex >= 0,
    hasNotes: noteIndex >= 0,
    records: dataset.rows.map((row, index) => ({
      row: index + 1, // data row number, counting from 1 after the header (as the CLI does)
      id: idIndex >= 0 ? row[idIndex] : null,
      note: noteIndex >= 0 ? row[noteIndex] : null,
      values: Object.fromEntries(header.map((name, column) => [name, row[column]])),
    })),
  };
  file.total = file.records.length;
  recordCache.set(datasetId, file);
  return file;
}

/**
 * What one model says about one file, or why it can't read it.
 * Returns { ok: true, predictions, counts, shares } or { ok: false, reason, missing }.
 */
export function getResult(datasetId, modelId) {
  const dataset = datasets[datasetId];
  const predictions = dataset.predictions[modelId];
  if (!predictions) {
    const model = getModel(modelId);
    const columns = getFile(datasetId).columns;
    return {
      ok: false,
      // Only the original pairings have a saved CLI error.
      reason: dataset.unavailable[modelId] ?? `This model requires ${model.inputs.length} columns. Use the expanded sample.`,
      missing: model.inputs.filter((name) => !columns.includes(name)),
    };
  }
  const counts = Object.fromEntries(
    LABELS.map((label) => [label, predictions.filter((p) => p === label).length]),
  );
  // Shares are formatted by Python (e.g. "57.1%"), because Python and JavaScript round
  // halves differently and the server's API uses Python's version too.
  return { ok: true, predictions, counts, shares: dataset.shares[modelId] };
}

export function canRead(datasetId, modelId) {
  return Boolean(datasets[datasetId].predictions[modelId]);
}

// The record a visitor sees inspected first: the first flagged row, or row 1.
export function firstFlaggedRow(datasetId, modelId) {
  const result = getResult(datasetId, modelId);
  if (!result.ok) return 1;
  const index = result.predictions.indexOf("Suspicious");
  return index >= 0 ? index + 1 : 1;
}

const wholeNumber = new Intl.NumberFormat("en-US");
export const formatCount = (n) => wholeNumber.format(n);
export const formatScore = (x) => x.toFixed(2);

// Whole numbers get thousands separators; everything else is shown exactly as in the file.
export function formatCell(value) {
  return /^(0|[1-9]\d{0,37})$/.test(value) ? wholeNumber.format(BigInt(value)) : value;
}

// "a, b and c"
export function listInWords(items) {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

// A model's name for menus, short enough for a phone screen ("Decision tree · 3 features").
// Sentences and results keep the full name from model_catalog.py.
export function shortModelName(model) {
  const algorithm = model.algorithm ?? (model.name.startsWith("Random forest") ? "Random forest" : "Decision tree");
  return `${algorithm} · ${model.inputs.length} features`;
}
