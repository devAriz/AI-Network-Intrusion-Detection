// Statistics about the data on screen now: the current Analyze CSV results or the Overview's
// example file. Everything here only counts labels that Python already gave; nothing here
// runs a model or guesses an attack type (the models only answer Normal or Suspicious).
import { describeColumns, inputText, stripLikePython } from "./alerts.js";
import { getResult, LABELS, MODELS, overviewModels } from "./overview.js";
import { ANALYSIS_MODELS, isUpgraded, UPGRADED } from "./mlCatalog.js";

// These three measurements are read by every model, so every source has them.
export const TRAFFIC_COLUMNS = ["duration_seconds", "bytes_sent", "bytes_received"];

// The ranges each measurement is counted in. Zero always has its own range, because "no
// bytes at all" or "no time at all" means something different from "a few". Every other
// range includes its lower bound and excludes its upper bound.
export const RANGES = {
  duration_seconds: {
    bounds: [1, 10, 60],
    labels: ["0 s", "Under 1 s", "1 s to under 10 s", "10 s to under 60 s", "60 s or more"],
  },
  bytes_sent: {
    bounds: [100, 1000, 10000],
    labels: ["0 bytes", "1 to 99", "100 to 999", "1,000 to 9,999", "10,000 or more"],
  },
  bytes_received: {
    bounds: [100, 1000, 10000],
    labels: ["0 bytes", "1 to 99", "100 to 999", "1,000 to 9,999", "10,000 or more"],
  },
};

// Which range a value falls in: 0 for zero, then one range per bound, then the open top.
export function binIndex(value, bounds) {
  if (value === 0) return 0;
  const index = bounds.findIndex((bound) => value < bound);
  return index === -1 ? bounds.length + 1 : index + 1;
}

// The Analyze results count only when they belong to the file and model selected now and
// nothing is running or failed. A pending, stale, failed or cleared analysis is never used.
export function analysisReady(analyze) {
  return Boolean(analyze?.current && analyze.result && !analyze.running && !analyze.error);
}

/**
 * The data sources that can be described right now, best first:
 * - "analysis": the current Analyze CSV results (from the local Python server);
 * - "overview": the Overview's example file with its chosen model, if that model can read it.
 * Each source gives its file name, the model that labelled it, its labels in row order and
 * a way to read a measurement of a row, exactly as Python read it (spaces stripped).
 */
export function trafficSources(overview, analyze) {
  const sources = [];
  if (analysisReady(analyze)) {
    const { result } = analyze;
    const { header, inputs } = describeColumns(result);
    const at = Object.fromEntries(inputs.map(({ name, index }) => [name, index]));
    sources.push({
      id: "analysis",
      key: `analysis:${result.analysisId}`,
      fileName: result.fileName,
      header,
      model: result.model,
      predictions: result.predictions,
      counts: result.counts,
      shares: result.shares,
      value: (row, column) => Number(inputText(result.rows[row - 1], at[column])),
    });
  }
  if (overview?.result?.ok) {
    const { file, model, result } = overview;
    sources.push({
      id: "overview",
      key: `overview:${file.id}:${model.id}`,
      datasetId: file.id,
      fileName: file.fileName,
      model: { id: model.id, name: model.name },
      predictions: result.predictions,
      counts: result.counts,
      shares: result.shares,
      value: (row, column) => Number(stripLikePython(file.records[row - 1].values[column])),
    });
  }
  return sources;
}

// The chosen source if it is available, otherwise the best one there is (or null).
export function pickSource(sources, choice) {
  return sources.find((source) => source.id === choice) ?? sources[0] ?? null;
}

/**
 * For each measurement, how many records fall in each range and how many of those the
 * model flagged. Every record is counted exactly once per measurement, so each
 * measurement's ranges add up to the number of records.
 */
export function trafficDistributions(source) {
  return TRAFFIC_COLUMNS.map((column) => {
    const { bounds, labels } = RANGES[column];
    const bins = labels.map((label) => ({ label, total: 0, Normal: 0, Suspicious: 0 }));
    source.predictions.forEach((prediction, index) => {
      const bin = bins[binIndex(source.value(index + 1, column), bounds)];
      bin.total += 1;
      bin[prediction] += 1;
    });
    return { column, bins, largest: Math.max(...bins.map((bin) => bin.total)) };
  });
}

// What one model said about a source's file, in the shape the comparison table uses.
function labelCounts(predictions) {
  return {
    ok: true,
    predictions,
    counts: Object.fromEntries(LABELS.map((label) => [label, predictions.filter((p) => p === label).length])),
  };
}

// The Overview compares the original four models. An upload that has the upgraded
// models' columns keeps its six-model comparison even after switching back to the tree.
export function comparisonModels(source) {
  if (source.id === "overview") return overviewModels(source.datasetId);
  if (isUpgraded(source.model.id)) return ANALYSIS_MODELS;
  const names = new Set(source.header?.map(stripLikePython));
  return UPGRADED.some((m) => m.inputs.every((name) => names.has(name))) ? ANALYSIS_MODELS : MODELS;
}

/**
 * Every model's labels for the source's file, or why a model can't read it.
 * - Overview files: the predictions saved in overview.json (made by predict_csv.py).
 * - The current analysis: the source's own model, plus any answers fetched from Python
 *   for the other models (`fetched`, keyed by model id). A model not asked yet is missing.
 */
export function modelResults(source, fetched = {}) {
  const results = {};
  for (const model of comparisonModels(source)) {
    if (model.id === source.model.id) {
      results[model.id] = labelCounts(source.predictions);
    } else if (source.id === "overview") {
      const saved = getResult(source.datasetId, model.id);
      results[model.id] = saved.ok ? labelCounts(saved.predictions) : { ok: false, error: saved.reason };
    } else if (fetched[model.id]) {
      const answer = fetched[model.id];
      results[model.id] = answer.ok ? labelCounts(answer.predictions) : { ok: false, error: answer.error };
    }
  }
  return results;
}

// How many records two models label the same way.
export function agreement(a, b) {
  return a.reduce((same, label, index) => same + (label === b[index] ? 1 : 0), 0);
}

// Rows (numbered from 1) where the models that could read the file don't all agree.
export function disagreements(results) {
  const lists = Object.values(results).filter((r) => r.ok).map((r) => r.predictions);
  if (lists.length < 2) return [];
  const rows = [];
  lists[0].forEach((label, index) => {
    if (lists.some((list) => list[index] !== label)) rows.push(index + 1);
  });
  return rows;
}
