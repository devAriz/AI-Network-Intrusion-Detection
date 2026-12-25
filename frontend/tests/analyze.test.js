import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  describeColumns, filterCounts, filterTraffic, groupAlerts, inputText, locateRow, orderAlerts, TRAFFIC_FILTERS,
  trafficValues, visibleRows,
} from "../src/alerts.js";
import { fetchExample, fetchExplanation, listExamples, predict } from "../src/api.js";
import { baseName, filteredCsv, firstLines, templateCsv, templateName } from "../src/download.js";
import { getFile, MODELS } from "../src/overview.js";

const data = JSON.parse(readFileSync(new URL("../src/data/overview.json", import.meta.url), "utf8"));
const demo = data.datasets.demo_3;
const tree = {
  rows: demo.rows, header: demo.header, predictions: demo.predictions.dt_3,
  inputs: demo.inputs.dt_3, patterns: [0, 1, 2, 3, 4, 1, 5],
};

test("switching models keeps the inspector in the filtered set", () => {
  const forest = { ...tree, predictions: demo.predictions.rf_3 };
  assert.deepEqual(visibleRows(tree, true), [2, 4, 6, 7]);
  const rows = visibleRows(forest, true);
  assert.deepEqual(rows, [2, 6, 7]);
  assert.deepEqual(locateRow(rows, 4, 25), { selectedRow: 2, page: 0 });
  assert.deepEqual(locateRow(rows, 7, 2), { selectedRow: 7, page: 1 });
  assert.deepEqual(locateRow([], 4, 25), { selectedRow: null, page: 0 });
});

test("literal searches cover identifiers, notes, numbers and labels in file order", () => {
  assert.deepEqual(visibleRows(tree, false, "  c04  "), [4]);
  assert.deepEqual(visibleRows(tree, true, "NO DATA"), [2, 6]);
  assert.deepEqual(visibleRows(tree, false, "0.5"), [1]);
  assert.deepEqual(visibleRows(tree, false, "normal"), [1, 3, 5]);
  assert.deepEqual(visibleRows(tree, true, "normal"), []);
  assert.deepEqual(visibleRows(tree, true, ".*"), []);
  assert.deepEqual(visibleRows(tree, false, "  "), [1, 2, 3, 4, 5, 6, 7]);
});

test("both pages use server column positions and preserve Python's header whitespace rules", () => {
  const result = {
    header: ["record_id", "\ufeffbytes_sent", "\u0085bytes_sent\u001c", "note"],
    inputs: ["bytes_sent"], input_columns: [2],
  };
  const columns = describeColumns(result);
  assert.equal(columns.idIndex, 0);
  assert.deepEqual(columns.inputs, [{ name: "bytes_sent", index: 2 }]);
  assert.deepEqual([...columns.used], [2]);
  assert.deepEqual(columns.others.map((column) => column.index), [1, 3]);
  assert.equal(inputText(["A", "wrong", "\u0085320\u001c", ""], 2), "320");
  assert.equal(describeColumns({ ...result, input_columns: undefined }).inputs[0].index, 2);
});

test("alert search narrows groups without mutating the downloaded file order", () => {
  const rows = visibleRows(tree, true);
  const columns = describeColumns(tree);
  assert.deepEqual(orderAlerts(tree, rows, "bytes_sent", columns), [7, 2, 4, 6]);
  assert.deepEqual(rows, [2, 4, 6, 7]);
  assert.deepEqual(groupAlerts(tree, rows)[0].rows, [2, 6]);
  assert.deepEqual(groupAlerts(tree, visibleRows(tree, true, "c06")), [{ rows: [6] }]);
});

test("filtered CSV includes every matching page, preserves quoted cells and uses CRLF", () => {
  const result = {
    header: ["user,id", "notes", "extra"],
    rows: [["0008", "ignored", "foo"], ["0123", 'He said "Hi", then left\nby train', ""], ["04", "A\rB", "z"]],
    predictions: ["Normal", "Suspicious", "Suspicious"],
  };
  const rows = visibleRows(result, true);
  assert.equal(filteredCsv(result, rows),
    '"user,id",notes,extra,prediction\r\n0123,"He said ""Hi"", then left\nby train",,Suspicious\r\n04,"A\rB",z,Suspicious\r\n');
  assert.equal(filteredCsv(result, []), '"user,id",notes,extra,prediction\r\n');
  assert.equal(baseName("capture.01.CSV"), "capture.01");
});

test("the prediction request keeps file bytes, the selected model and original server CSV", async (t) => {
  const bytes = new Uint8Array([65, 44, 66]);
  const serverResult = {
    ...tree, ok: true, model: { id: "dt_3" }, counts: { Normal: 3, Suspicious: 4 },
    shares: { Normal: "42.9%", Suspicious: "57.1%" }, csv: "unchanged\r\n",
  };
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json(serverResult));
  assert.deepEqual(await predict(bytes, "dt_3"), serverResult);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.equal(url, "/api/predict?model=dt_3");
  assert.equal(options.method, "POST");
  assert.equal(options.headers["Content-Type"], "text/csv");
  assert.equal(options.body, bytes);
});

test("invalid-file responses preserve column hints and do not report an offline server", async (t) => {
  const error = "required column 'bytes_received' is missing";
  const columns = ["bytes_sent", "duration_seconds"];
  t.mock.method(globalThis, "fetch", async () => Response.json({ ok: false, error, columns }));
  const result = await predict(new Uint8Array(), "dt_3");
  assert.equal(result.ok, false);
  assert.equal(result.error, error);
  assert.deepEqual(result.columns, columns);
  assert.equal(result.status, 200);
  assert.ok(!result.serverDown);
});

test("all three local API calls surface the server's specific 503 message", async (t) => {
  const error = "Required file is missing. Run the preparation step.";
  t.mock.method(globalThis, "fetch", async () => Response.json({ error }, { status: 503 }));
  for (const result of await Promise.all([listExamples(), fetchExample("demo"), predict(new Uint8Array(), "dt_3")])) {
    assert.equal(result.status, 503);
    assert.equal(result.error, error);
    assert.ok(!result.serverDown);
  }
});

test("an offline server, proxy error and mismatched result cannot produce a download", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => { throw new TypeError("offline"); });
  assert.equal((await predict(new Uint8Array(), "dt_3")).serverDown, true);
  assert.equal((await fetchExample("demo")).serverDown, true);
  assert.equal(await listExamples(), null);
  fetch.mock.mockImplementation(async () => new Response("proxy error", { status: 502 }));
  assert.equal((await predict(new Uint8Array(), "dt_3")).serverDown, true);
  fetch.mock.mockImplementation(async () => Response.json({ ok: true, model: { id: "rf_3" } }));
  assert.equal((await predict(new Uint8Array(), "dt_3")).ok, false);
});

test("a failed example list can recover without a page reload", async (t) => {
  const list = [{ id: "demo", title: "Classroom demo", file: "data/example.csv" }];
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json([]));
  assert.equal(await listExamples(), null);
  fetch.mock.mockImplementation(async () => Response.json(list));
  assert.deepEqual(await listExamples(), list);
  assert.deepEqual(await listExamples(), list);
  assert.equal(fetch.mock.callCount(), 2);
});

test("traffic filters keep alerts that match every chosen filter, by the values Python read", () => {
  const columns = describeColumns(tree);
  const alerts = visibleRows(tree, true); // rows 2, 4, 6 and 7
  assert.deepEqual(trafficValues(tree, 4, columns), { duration_seconds: 4, bytes_sent: 0, bytes_received: 15 });
  assert.deepEqual(filterTraffic(tree, alerts, [], columns), [2, 4, 6, 7]);
  assert.deepEqual(filterTraffic(tree, alerts, ["silent"], columns), [2, 6]);
  assert.deepEqual(filterTraffic(tree, alerts, ["no_reply"], columns), [2, 6, 7]);
  assert.deepEqual(filterTraffic(tree, alerts, ["instant"], columns), [2, 6, 7]);
  assert.deepEqual(filterTraffic(tree, alerts, ["no_reply", "silent"], columns), [2, 6]);
  assert.deepEqual(filterTraffic(tree, alerts, ["large"], columns), []);
  assert.deepEqual(filterCounts(tree, alerts, columns), { silent: 2, no_reply: 3, instant: 3, large: 0 });
  // Filters keep the order they are given (e.g. most bytes sent first).
  assert.deepEqual(filterTraffic(tree, [7, 6, 2], ["instant"], columns), [7, 6, 2]);
  assert.equal(TRAFFIC_FILTERS.length, 4);
});

test("traffic filters read padded cells and the server's column positions", () => {
  const result = {
    header: ["id", "bytes_received", "duration_seconds", "bytes_sent", "bytes_received"],
    inputs: ["duration_seconds", "bytes_sent", "bytes_received"], input_columns: [2, 3, 4],
    rows: [["a", "999", " 0 ", "12000", " 0"]], predictions: ["Suspicious"],
  };
  const columns = describeColumns(result);
  assert.deepEqual(trafficValues(result, 1, columns), { duration_seconds: 0, bytes_sent: 12000, bytes_received: 0 });
  assert.deepEqual(filterTraffic(result, [1], ["no_reply", "instant", "large"], columns), [1]);
});

test("each model's template has its required columns in order and one demo row", () => {
  for (const model of MODELS) {
    const example = getFile(model.demo_dataset).records[0];
    const [header, row, end] = templateCsv(model, example).split("\r\n");
    assert.deepEqual(header.split(","), ["connection_id", ...model.inputs]);
    assert.equal(row.split(",")[0], "c01");
    assert.equal(row.split(",").length, model.inputs.length + 1);
    assert.equal(end, "");
    assert.equal(templateName(model), `nids_template_${model.inputs.length}_columns.csv`);
  }
  const [tree] = MODELS;
  assert.equal(templateCsv(tree, getFile("demo_3").records[0]),
    "connection_id,duration_seconds,bytes_sent,bytes_received\r\nc01,0.5,320,1200\r\n");
});

test("a download preview keeps quoted line breaks inside one line", () => {
  const csv = 'id,note,prediction\r\na,"two\r\nlines",Normal\r\nb,x,Suspicious\r\n';
  assert.deepEqual(firstLines(csv, 2), ["id,note,prediction", 'a,"two\r\nlines",Normal']);
  assert.deepEqual(firstLines(csv, 9), ["id,note,prediction", 'a,"two\r\nlines",Normal', "b,x,Suspicious"]);
  assert.deepEqual(firstLines("a,b\nc,d", 5), ["a,b", "c,d"]);
});

test("an explanation request sends one row and never shows an incomplete answer", async (t) => {
  const csv = "duration_seconds,bytes_sent,bytes_received\n0,0,0\n";
  const reply = { ok: true, steps: ["bytes sent 0 is at most 28.5"], label: "Suspicious",
    training_counts: { Normal: 1, Suspicious: 9 }, training_total: 10 };
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json(reply));
  assert.deepEqual(await fetchExplanation(csv, "dt_3"), reply);
  const [url, options] = fetch.mock.calls[0].arguments;
  assert.equal(url, "/api/explain?model=dt_3");
  assert.equal(options.body, csv);
  assert.equal(options.headers["Content-Type"], "text/csv");

  fetch.mock.mockImplementation(async () => Response.json({ ok: true, label: "Suspicious" }));
  assert.equal((await fetchExplanation(csv, "dt_3")).ok, false);
  fetch.mock.mockImplementation(async () => Response.json({ error: "Unknown API address." }, { status: 404 }));
  assert.match((await fetchExplanation(csv, "dt_3")).error, /restart serve_dashboard\.py/);
  fetch.mock.mockImplementation(async () => { throw new TypeError("offline"); });
  assert.match((await fetchExplanation(csv, "dt_3")).error, /isn't running/);
});
