import test from "node:test";
import assert from "node:assert/strict";
import { alertDoubt, describeAlert, headline, sevenNumbers } from "../src/useLiveState.js";
import { menuViews, viewFromHash } from "../src/views.js";

const S = 1_000_000;
const SCAN = { connections: 501, ports: 498, same_port: 2, no_reply_share: 0.996, avg_sent: 0.1, avg_received: 0.1, avg_seconds: 0.004 };
const FLOOD = { ...SCAN, connections: 2904, ports: 1, same_port: 2904, no_reply_share: 0 };
const alert = (end, numbers = SCAN) => ({ source: "A", target: "B", end_us: end * S, numbers });
const status = (changes = {}) => ({
  running: true, error: "", updated_us: 100 * S, alerts: [],
  window: { reasons: [] }, last_window: { start_us: 60 * S, connections: 5, reliable: true, reasons: [] }, ...changes,
});
const tone = (changes) => headline(status(changes)).tone;

test("alerts say what happened, without naming an attack", () => {
  assert.equal(describeAlert(SCAN), "Tried 498 different ports in 30 seconds");
  assert.equal(describeAlert(FLOOD), "Made 2,904 connections to one port in 30 seconds");
  assert.equal(describeAlert({ connections: 31, ports: 2 }), "Made 31 connections to 2 ports in 30 seconds");
  assert.equal(sevenNumbers(SCAN).length, 7);
  assert.deepEqual(sevenNumbers(SCAN)[3], ["No data came back", "100%"]);
});

test("an alert stays at the top for a minute after its window is scored", () => {
  assert.equal(tone({ alerts: [alert(90)] }), "alert");
  assert.equal(tone({ alerts: [alert(34)] }), "alert");
  assert.equal(tone({ alerts: [alert(33)] }), "quiet");
});

test("doubtful capture is never shown as no alert", () => {
  const late = "the detector started part-way through";
  assert.equal(tone(), "quiet");
  const silent = headline(status({ last_window: { connections: 0, reliable: true, reasons: [] } }));
  assert.equal(silent.title, "No traffic seen");
  assert.equal(tone({ last_window: { reliable: false, reasons: [late] } }), "unsure");
  assert.equal(tone({ window: { reasons: ["packets were dropped"] } }), "unsure");
  assert.equal(tone({ last_window: null, window: { reasons: [late] } }), "waiting");
  const both = headline(status({ alerts: [alert(90)], window: { reasons: ["packets were dropped"] } }));
  assert.equal(both.tone, "alert");
  assert.match(both.detail, /Capture unreliable: packets were dropped/);
});

test("the page says when it is too early to test", () => {
  const late = "the detector started part-way through";
  const first = headline(status({ last_window: null, window: { reasons: [late] } }));
  assert.equal(first.title, "Starting");
  const second = headline(status({ last_window: null, window: { reasons: [] } }));
  assert.equal(second.title, "Watching");
});

test("an alert from an unreliable window says so", () => {
  const doubtful = { ...alert(90), windows: 1, reasons: ["packets were dropped"] };
  assert.equal(alertDoubt(doubtful), "Capture was unreliable in this window: packets were dropped.");
  assert.match(alertDoubt({ ...doubtful, windows: 3 }), /^Capture was unreliable in at least one of these windows:/);
  assert.equal(alertDoubt({ ...doubtful, reasons: [] }), "");
  assert.equal(alertDoubt(alert(90)), "");   // written by an older detector
  assert.match(headline(status({ alerts: [doubtful] })).detail, /Capture unreliable: packets were dropped\./);
  const both = headline(status({ alerts: [doubtful], window: { reasons: ["packets were dropped"] } }));
  assert.equal(both.detail.match(/packets were dropped/g).length, 1);
});

test("a stopped detector never shows an old alert as current", () => {
  const stopped = headline(status({ running: false, error: "Adapter gone.", alerts: [alert(99)] }));
  assert.equal(stopped.tone, "stopped");
  assert.match(stopped.detail, /Adapter gone\. Last update at/);
  assert.equal(headline({ running: false, error: "", updated_us: null, alerts: [] }).detail, "");
});

test("the menu leaves out hidden pages and pages whose model is missing", () => {
  const ids = (has) => menuViews(has).map((view) => view.id);
  const always = ["overview", "analyze", "alerts", "attacks", "performance"];
  assert.deepEqual(ids({ radar: true, live: true }), [...always, "radar", "live"]);
  assert.deepEqual(ids({ radar: false, live: false }), always);
  assert.equal(viewFromHash("#/about").id, "about");
  assert.equal(viewFromHash("#/game").id, "game");
});
