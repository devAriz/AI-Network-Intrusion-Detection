import assert from "node:assert/strict";
import test from "node:test";
import { BENCHMARK, MODELS } from "../src/overview.js";
import { importanceRows, inputLabel } from "../src/importance.js";

test("input names read plainly, including yes/no category columns", () => {
  assert.equal(inputLabel("bytes_sent"), "Bytes sent");
  assert.equal(inputLabel("wrong_fragment"), "Wrong fragments");
  assert.equal(inputLabel("service_http"), "Service = http");
  assert.equal(inputLabel("service_ftp_data"), "Service = ftp_data");
  assert.equal(inputLabel("flag_S0"), "Flag = S0");
  assert.equal(inputLabel("protocol_type_icmp"), "Protocol = icmp");
  assert.equal(inputLabel("something_else"), "something_else");
});

test("every model's saved importances are ordered and add up to about one", () => {
  for (const model of MODELS) {
    const { rows, rest } = importanceRows(BENCHMARK.details[model.id].top_inputs);
    assert.ok(rows.length >= 3, model.id);
    for (let i = 1; i < rows.length; i += 1) assert.ok(rows[i - 1].share >= rows[i].share, model.id);
    const total = rows.reduce((sum, r) => sum + r.share, 0) + rest;
    assert.ok(Math.abs(total - 1) < 0.002, `${model.id}: ${total}`);
  }
  // The original tree relies almost entirely on bytes sent (94.7%), as saved at training time.
  const tree = importanceRows(BENCHMARK.details.dt_3.top_inputs);
  assert.deepEqual(tree.rows.map((r) => r.input), ["bytes_sent", "bytes_received", "duration_seconds"]);
  assert.equal(tree.rows[0].share, 0.9467);
  assert.equal(tree.rest, 0);
  // The 9-input forest spreads it out; its top 8 leave about 12% to the other inputs.
  assert.equal(importanceRows(BENCHMARK.details.rf_ext.top_inputs).rest, 0.1204);
});
