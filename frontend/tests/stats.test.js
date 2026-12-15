import assert from "node:assert/strict";
import test from "node:test";
import { getFile, getModel, getResult, MODELS } from "../src/overview.js";
import {
  agreement, analysisReady, binIndex, disagreements, modelResults, pickSource, RANGES,
  trafficDistributions, trafficSources,
} from "../src/stats.js";

// The Overview state as useOverviewState gives it, for one dataset and model.
const overviewOf = (datasetId, modelId) => ({
  file: getFile(datasetId), model: getModel(modelId), result: getResult(datasetId, modelId),
});

// A finished Analyze CSV result as the local server sends it, made from a saved dataset.
function analysisOf(datasetId, modelId, extra = {}) {
  const file = getFile(datasetId);
  const result = getResult(datasetId, modelId);
  const header = Object.keys(file.records[0].values);
  const model = getModel(modelId);
  return {
    current: true, running: false, error: null,
    result: {
      analysisId: 7, fileName: file.fileName, model: { id: model.id, name: model.name },
      header, rows: file.records.map((r) => header.map((name) => r.values[name])),
      predictions: result.predictions, inputs: model.inputs,
      input_columns: model.inputs.map((name) => header.indexOf(name)),
      counts: result.counts, shares: result.shares,
    },
    ...extra,
  };
}

test("each range includes its lower bound and excludes its upper bound; zero stands alone", () => {
  const seconds = RANGES.duration_seconds.bounds;
  assert.deepEqual([0, 0.001, 0.999, 1, 9.99, 10, 59.9, 60, 58329].map((v) => binIndex(v, seconds)),
    [0, 1, 1, 2, 2, 3, 3, 4, 4]);
  const bytes = RANGES.bytes_sent.bounds;
  assert.deepEqual([0, 1, 99, 100, 999, 1000, 9999, 10000, 1379963888].map((v) => binIndex(v, bytes)),
    [0, 1, 1, 2, 2, 3, 3, 4, 4]);
  for (const range of Object.values(RANGES)) assert.equal(range.labels.length, range.bounds.length + 2);
});

test("every distribution sums to the file size for every readable dataset and model", () => {
  for (const datasetId of ["demo_3", "demo_9", "sample"]) {
    for (const model of MODELS) {
      const overview = overviewOf(datasetId, model.id);
      if (!overview.result.ok) continue;
      const [source] = trafficSources(overview, null);
      for (const { bins } of trafficDistributions(source)) {
        assert.equal(bins.reduce((sum, bin) => sum + bin.total, 0), overview.file.total);
        assert.equal(bins.reduce((sum, bin) => sum + bin.Suspicious, 0), overview.result.counts.Suspicious);
        for (const bin of bins) assert.equal(bin.Normal + bin.Suspicious, bin.total);
      }
    }
  }
});

test("values are read from the right row, as Python read them", () => {
  const [source] = trafficSources(overviewOf("demo_3", "dt_3"), null);
  // Row 4 of example_unlabeled.csv is c04: 4 seconds, 0 bytes sent, 15 bytes received.
  assert.equal(source.value(4, "duration_seconds"), 4);
  assert.equal(source.value(4, "bytes_sent"), 0);
  assert.equal(source.value(4, "bytes_received"), 15);
  // The analysis source reads the server's column positions, even with padded names.
  const analyze = analysisOf("demo_3", "dt_3");
  analyze.result.header = analyze.result.header.map((name) => ` ${name} `);
  analyze.result.rows = analyze.result.rows.map((cells) => cells.map((cell) => ` ${cell}\t`));
  const [fromServer] = trafficSources(null, analyze);
  assert.equal(fromServer.value(4, "duration_seconds"), 4);
  assert.equal(fromServer.value(4, "bytes_received"), 15);
});

test("the current analysis is preferred, and the Overview is used when chosen or alone", () => {
  const sources = trafficSources(overviewOf("demo_9", "rf_ext"), analysisOf("sample", "dt_3"));
  assert.deepEqual(sources.map((s) => s.id), ["analysis", "overview"]);
  assert.equal(pickSource(sources, "analysis").fileName, "demo_heldout_sample.csv");
  assert.equal(pickSource(sources, "overview").fileName, "example_extended.csv");
  assert.equal(pickSource(sources, "overview").model.id, "rf_ext");
  // Asking for the analysis when there is none falls back to the Overview.
  const alone = trafficSources(overviewOf("demo_3", "dt_3"), { current: false, result: null });
  assert.equal(pickSource(alone, "analysis").id, "overview");
});

test("pending, stale, failed or cleared analyses and incompatible Overview pairs are never used", () => {
  const ready = analysisOf("demo_3", "dt_3");
  assert.equal(analysisReady(ready), true);
  assert.equal(analysisReady({ ...ready, running: true }), false);
  assert.equal(analysisReady({ ...ready, current: false }), false); // another file or model chosen
  assert.equal(analysisReady({ ...ready, error: { message: "x" } }), false);
  assert.equal(analysisReady({ ...ready, result: null }), false); // cleared
  // The 3-column demo can't be read by a 9-feature model, so the Overview offers nothing.
  const incompatible = overviewOf("demo_3", "dt_ext");
  assert.equal(incompatible.result.ok, false);
  assert.deepEqual(trafficSources(incompatible, { ...ready, running: true }), []);
  assert.equal(pickSource([], "overview"), null);
});

test("the classroom demo goes from 4 of 7 flagged (tree) to 3 of 7 (forest)", () => {
  const tree = pickSource(trafficSources(overviewOf("demo_3", "dt_3"), null), "overview");
  const forest = pickSource(trafficSources(overviewOf("demo_3", "rf_3"), null), "overview");
  assert.equal(tree.counts.Suspicious, 4);
  assert.equal(forest.counts.Suspicious, 3);
  const results = modelResults(tree);
  assert.equal(results.dt_ext.ok, false);
  assert.match(results.dt_ext.error, /required column/);
  assert.equal(agreement(results.dt_3.predictions, results.rf_3.predictions), 6);
  assert.deepEqual(disagreements(results), [4]); // c04: the tree flags it, the forest doesn't
});

test("the 400-record sample: every model's counts and the analysis comparison", () => {
  const flagged = MODELS.map((m) => getResult("sample", m.id).counts.Suspicious);
  assert.deepEqual(flagged, [17, 17, 23, 25]);
  const analysis = pickSource(trafficSources(null, analysisOf("sample", "dt_3")), "analysis");
  // Before the other models are asked, only the analysis's own model is known.
  assert.deepEqual(Object.keys(modelResults(analysis)), ["dt_3"]);
  const fetched = {
    rf_3: { ok: true, predictions: getResult("sample", "rf_3").predictions },
    dt_ext: { ok: false, error: "the server is busy" },
  };
  const results = modelResults(analysis, fetched);
  assert.deepEqual(Object.keys(results), ["dt_3", "rf_3", "dt_ext"]);
  assert.equal(results.rf_3.counts.Suspicious, 17);
  assert.equal(results.dt_ext.ok, false);
  const all = MODELS.map((m) => getResult("sample", m.id).predictions);
  for (const labels of all) assert.equal(labels.length, 400);
});
