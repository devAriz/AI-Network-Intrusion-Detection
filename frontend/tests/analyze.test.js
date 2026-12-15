import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import {
  describeColumns, groupAlerts, inputText, locateRow, orderAlerts, visibleRows,
} from "../src/alerts.js";
import { fetchExample, listExamples, predict } from "../src/api.js";
import { baseName, filteredCsv } from "../src/download.js";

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
