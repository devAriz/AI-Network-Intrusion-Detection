import test from "node:test";
import assert from "node:assert/strict";
import { createQrMatrix } from "../src/qrSvg.js";
import { formatReplayClock, mergeReplayEvents } from "../src/useRadarState.js";
import { checkScanLikePreview, GAME_PRESETS } from "../src/useGameState.js";

test("mergeReplayEvents prepends newest flows first and enforces row cap", () => {
  const first = mergeReplayEvents([], [{ seq: 0 }, { seq: 1 }, { seq: 2 }], 4);
  assert.deepEqual(first.map((e) => e.seq), [2, 1, 0]);
  const second = mergeReplayEvents(first, [{ seq: 3 }, { seq: 4 }], 4);
  assert.deepEqual(second.map((e) => e.seq), [4, 3, 2, 1]);
});

test("formatReplayClock renders mm:ss cleanly", () => {
  assert.equal(formatReplayClock(0), "0:00");
  assert.equal(formatReplayClock(38_479), "0:38");
  assert.equal(formatReplayClock(177_762), "2:57");
});

test("checkScanLikePreview distinguishes scan presets from normal browsing", () => {
  const fastScan = GAME_PRESETS.find((p) => p.id === "fast_syn").values;
  const slowStealth = GAME_PRESETS.find((p) => p.id === "slow_stealth").values;
  const normalWeb = GAME_PRESETS.find((p) => p.id === "normal_web").values;
  assert.equal(checkScanLikePreview(fastScan).eligible, true);
  assert.equal(checkScanLikePreview(slowStealth).eligible, true);
  assert.equal(checkScanLikePreview(normalWeb).eligible, false);
});

test("createQrMatrix builds valid square QR matrices with finder patterns for LAN URLs", () => {
  const matrix = createQrMatrix("http://192.168.137.1:8766/play");
  assert.equal(matrix.length, 25); // Version 2 (25x25) fits 30-byte URL
  assert.ok(matrix.every((row) => row.length === matrix.length));
  // Verify top-left 7x7 finder outer ring and 3x3 dark center
  for (let i = 0; i < 7; i++) {
    assert.equal(matrix[0][i], 1);
    assert.equal(matrix[6][i], 1);
    assert.equal(matrix[i][0], 1);
    assert.equal(matrix[i][6], 1);
  }
  assert.equal(matrix[3][3], 1);
  assert.equal(matrix[1][1], 0);
  // Both ISO/IEC 18004 format-info copies (top-left and secondary) must match identically.
  const n = matrix.length;
  const topLeftCoords = [
    [8, 0], [8, 1], [8, 2], [8, 3], [8, 4], [8, 5], [8, 7], [8, 8],
    [7, 8], [5, 8], [4, 8], [3, 8], [2, 8], [1, 8], [0, 8],
  ];
  const copy1 = topLeftCoords.map(([y, x]) => matrix[y][x]).join("");
  const copy2 = Array.from({ length: 15 }, (_, i) =>
    i < 7 ? matrix[n - 1 - i][8] : matrix[8][n - 15 + i]
  ).join("");
  assert.equal(copy1, copy2);
  assert.equal(matrix[n - 8][8], 1); // fixed dark module
});
