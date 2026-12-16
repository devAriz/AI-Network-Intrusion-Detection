import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { templateCsv, templateName } from "../src/download.js";
import explainError, { smallerModel } from "../src/explainError.js";
import { ANALYSIS_MODELS, UPGRADED } from "../src/mlCatalog.js";
import { COLUMN_HELP, COLUMN_LABELS, getFile, getModel, MODELS } from "../src/overview.js";
import { comparisonModels, modelResults, trafficSources } from "../src/stats.js";

// This example contains only NSL-KDD fields and a record ID, with no quoted cells.
const [first, ...records] = readFileSync(new URL("../../data/example_ml.csv", import.meta.url), "utf8")
  .trimEnd().split(/\r?\n/);
const header = first.split(",");
const full = getModel("ml_full");
const compact = getModel("ml_compact");

test("the expanded example adds measurements to the same 400 records, with no answer columns", () => {
  assert.equal(records.length, 400);
  assert.deepEqual(header, ["record_id", ...full.inputs]);
  assert.equal(header.length, 41);
  assert.equal(new Set(header).size, 41);
  assert.deepEqual(records.map((line) => line.split(",")[0]), getFile("sample").records.map((r) => r.id));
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
    }
    assert.throws(() => templateCsv({ ...model, sample: {} }), /missing a value/);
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
