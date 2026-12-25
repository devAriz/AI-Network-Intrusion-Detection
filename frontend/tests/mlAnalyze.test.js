import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { templateCsv, templateName } from "../src/download.js";
import explainError, { smallerModel } from "../src/explainError.js";
import {
  ANALYSIS_MODELS, isUpgraded, ML_EXAMPLE, ML_RESULTS, RECOMMENDED_MODEL, UPGRADED, UPGRADED_HELP,
} from "../src/mlCatalog.js";
import {
  COLUMN_HELP, COLUMN_LABELS, DATASETS, getFile, getModel, MEASUREMENTS, MODELS, shortModelName,
} from "../src/overview.js";
import { comparisonModels, modelResults, trafficSources } from "../src/stats.js";

// The training example (ml_examples.py --write): NSL-KDD fields and a record ID, no quoted cells.
const [first, ...records] = readFileSync(new URL(`../../${ML_EXAMPLE.file}`, import.meta.url), "utf8")
  .trimEnd().split(/\r?\n/);
const header = first.split(",");
const full = getModel("ml_full");
const compact = getModel("ml_compact");

test("the six-model catalog keeps the original Overview and identifies one recommendation", () => {
  assert.deepEqual(ANALYSIS_MODELS, [...MODELS, ...UPGRADED]);
  assert.equal(new Set(ANALYSIS_MODELS.map((m) => m.id)).size, 6);
  assert.deepEqual(MODELS.map((m) => m.id), ["dt_3", "rf_3", "dt_ext", "rf_ext"]);
  assert.deepEqual(UPGRADED.filter((m) => m.recommended), [RECOMMENDED_MODEL]);
  assert.equal(getModel("unknown"), getModel("dt_3"));
  assert.deepEqual(MEASUREMENTS, getFile("demo_9").columns);
  assert.equal(MEASUREMENTS.length, 9);
  assert.deepEqual(getFile("demo_3").columns, ["duration_seconds", "bytes_sent", "bytes_received"]);
  for (const model of ANALYSIS_MODELS) {
    assert.equal(getModel(model.id), model);
    assert.equal(isUpgraded(model.id), UPGRADED.includes(model));
  }
  for (const model of UPGRADED) {
    assert.equal(shortModelName(model), `${model.algorithm} · ${model.inputs.length} features`);
    assert.ok(Number.isFinite(model.threshold) && model.threshold >= 0 && model.threshold <= 1);
  }
});

test("the catalog keeps templates separate from scores and the Overview keeps its three files", () => {
  const allowed = ["algorithm", "id", "inputs", "name", "recommended", "sample", "schema", "threshold"];
  for (const model of UPGRADED) assert.deepEqual(Object.keys(model).sort(), allowed);
  assert.deepEqual(DATASETS.map((d) => d.id), ["demo_3", "demo_9", "sample"]);
});

test("the results export contains aggregate metrics only, with no clean test for ml_full", () => {
  const { independent, comparison } = ML_RESULTS;
  assert.deepEqual(Object.keys(ML_RESULTS).sort(), [
    "comparison", "freeze_sha256", "independent", "recommended", "scores_sha256",
  ]);
  assert.equal(ML_RESULTS.recommended, RECOMMENDED_MODEL.id);
  assert.equal(ML_RESULTS.recommended, "ml_compact");
  assert.equal(Object.hasOwn(independent.metrics, "ml_full"), false);
  for (const [cohort, models] of [[independent, [...MODELS, compact]], [comparison, ANALYSIS_MODELS]]) {
    assert.deepEqual(Object.keys(cohort).sort(), ["attacks", "dataset", "metrics", "normal", "rows"]);
    assert.deepEqual(Object.keys(cohort.metrics).sort(), models.map((m) => m.id).sort());
    for (const scores of Object.values(cohort.metrics)) {
      assert.ok(Object.values(scores).every(Number.isFinite));
      assert.equal(scores.tp + scores.fn, cohort.attacks);
      assert.equal(scores.tn + scores.fp, cohort.normal);
      assert.equal(scores.recall, scores.tp / cohort.attacks);
      assert.equal(scores.accuracy, (scores.tp + scores.tn) / cohort.rows);
      assert.equal(scores.fpr, scores.fp / cohort.normal);
    }
  }
  assert.deepEqual([independent.rows, independent.attacks, independent.normal], [22544, 12833, 9711]);
  assert.deepEqual([comparison.rows, comparison.attacks, comparison.normal], [25195, 1532, 23663]);
  const counts = ({ tp, fn, fp, tn }) => [tp, fn, fp, tn];
  assert.deepEqual(counts(independent.metrics.ml_compact), [10336, 2497, 962, 8749]);
  assert.deepEqual(counts(comparison.metrics.ml_compact), [972, 560, 977, 22686]);
  assert.deepEqual(counts(comparison.metrics.ml_full), [1358, 174, 1289, 22374]);
});

test("the training example has 400 training records with all 40 inputs and no answer columns", () => {
  assert.equal(ML_EXAMPLE.file, "data/example_ml_training.csv");
  assert.equal(records.length, 400);
  assert.deepEqual(header, ["record_id", ...full.inputs]);
  assert.equal(header.length, 41);
  assert.equal(new Set(header).size, 41);
  const ids = records.map((line) => line.split(",")[0]);
  assert.equal(new Set(ids).size, 400);
  // None of them is in the held-out sample (the full check is in tests/test_ml_inference.py).
  const heldOut = new Set(getFile("sample").records.map((r) => r.id));
  assert.equal(ids.filter((id) => heldOut.has(id)).length, 0);
  for (const name of ["label", "attack_type", "difficulty", "prediction", "num_outbound_cmds"]) {
    assert.ok(!header.includes(name));
  }
});

test("both wider templates include just the expected inputs, one complete example and an ID", () => {
  assert.deepEqual(UPGRADED.map((m) => m.id).sort(), ["ml_compact", "ml_full"]);
  assert.equal(UPGRADED.filter((m) => m.recommended).length, 1);
  for (const [model, width] of [[compact, 16], [full, 40]]) {
    assert.equal(model.inputs.length, width);
    assert.ok(model.inputs.every((name) => header.includes(name)));
    assert.equal(templateName(model), `nids_template_${width}_columns.csv`);
    const [names, values, end] = templateCsv(model).split("\r\n");
    assert.deepEqual(names.split(","), ["connection_id", ...model.inputs]);
    assert.equal(end, "");
    assert.ok(values.split(",")[0]);
    assert.deepEqual(values.split(",").slice(1), model.inputs.map((name) => String(model.sample[name]).trim()));
    for (const name of model.inputs) {
      assert.ok(COLUMN_LABELS[name]?.trim(), name);
      assert.ok(COLUMN_HELP[name]?.[0]?.trim() && COLUMN_HELP[name]?.[1]?.trim(), name);
      assert.ok(UPGRADED_HELP[name]?.[0]?.trim() && UPGRADED_HELP[name]?.[1]?.trim(), name);
    }
    assert.throws(() => templateCsv({ ...model, sample: {} }), /missing a value/);
    assert.throws(() => templateCsv({ ...model, sample: undefined }), /missing a value/);
  }
});

test("recovery only offers a smaller model when the header has each of its inputs once", () => {
  const basic = getModel("dt_3").inputs;
  const nine = getModel("dt_ext").inputs;
  assert.equal(smallerModel(full, compact.inputs)?.id, "ml_compact");
  assert.equal(smallerModel(full, nine)?.inputs.length, 9);
  assert.equal(smallerModel(compact, nine)?.inputs.length, 9);
  assert.equal(smallerModel(full, basic)?.inputs.length, 3);
  assert.equal(smallerModel(full, [...basic, "bytes_sent"]), null);
  assert.equal(smallerModel(full, [...basic, "Prediction"]), null);
  assert.equal(smallerModel(full, [...compact.inputs, ""]), getModel("dt_3"));
  assert.equal(smallerModel(full, [...compact.inputs, "note", "note"]), getModel("dt_3"));
  assert.equal(smallerModel(full, basic.slice(1)), null);
  assert.equal(smallerModel(full, null), null);
  assert.match(explainError("required column 'land' is missing.", full, compact.inputs), /missing 24 of the 40/);
});

test("a wider upload keeps its comparison after a model switch, while legacy files retain four", () => {
  const original = getModel("dt_3");
  assert.equal(ANALYSIS_MODELS.length, 6);
  assert.equal(MODELS.length, 4);
  for (const model of [compact, full, original]) {
    assert.equal(comparisonModels({ model, header: header.map((name) => ` ${name} `) }), ANALYSIS_MODELS);
  }
  assert.equal(comparisonModels({ model: original, header: compact.inputs }), ANALYSIS_MODELS);
  assert.equal(comparisonModels({ model: original, header: getModel("dt_ext").inputs }), MODELS);
  assert.equal(comparisonModels({ id: "overview", model: original, header }), MODELS);
  // A comparison must not read the current analysis while a newer request is in flight.
  const result = { model: full, predictions: [], header, inputs: full.inputs };
  const [source] = trafficSources(null, { current: true, result });
  assert.deepEqual(Object.keys(modelResults(source)), ["ml_full"]);
  assert.deepEqual(trafficSources(null, { current: false, running: true, result }), []);
  assert.deepEqual(trafficSources(null, { current: false, error: {}, result }), []);
});
