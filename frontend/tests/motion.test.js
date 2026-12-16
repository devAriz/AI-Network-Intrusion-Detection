import assert from "node:assert/strict";
import test from "node:test";
import { animate, MAX_FRAME_STEP } from "../src/motion.js";

// A stand-in for the browser's frame clock: the test decides when each frame happens.
function fakeFrames() {
  let waiting = null;
  let cancelled = 0;
  globalThis.requestAnimationFrame = (callback) => { waiting = callback; return 1; };
  globalThis.cancelAnimationFrame = () => { waiting = null; cancelled += 1; };
  return {
    // Runs the waiting frame at time `now`. Returns false if nothing was waiting.
    at(now) {
      const callback = waiting;
      waiting = null;
      if (!callback) return false;
      callback(now);
      return true;
    },
    get cancelled() { return cancelled; },
  };
}

test("an animation runs from exactly 0 to exactly 1 and never goes backwards", () => {
  const frames = fakeFrames();
  const seen = [];
  animate(500, (e) => seen.push(e));
  for (let now = 1000; frames.at(now); now += 16);
  assert.equal(seen[0], 0);
  assert.equal(seen.at(-1), 1);
  for (let i = 1; i < seen.length; i += 1) assert.ok(seen[i] >= seen[i - 1], `frame ${i}`);
  assert.ok(seen.length > 20, `${seen.length} frames for half a second at 60 per second`);
});

test("an animation of zero length draws the end state once and stops", () => {
  for (const ms of [0, -5]) {
    const frames = fakeFrames();
    const seen = [];
    animate(ms, (e) => seen.push(e));
    frames.at(1000);
    assert.deepEqual(seen, [1], `${ms} ms`);
    assert.equal(frames.at(1016), false, "no further frame is requested");
  }
});

test("a first frame stamped before the animation started does not give negative progress", () => {
  // This is what happened on loading: the page was busy, the frame's timestamp was taken
  // before the count started, and the count briefly showed "-2 of 7".
  const frames = fakeFrames();
  const seen = [];
  animate(500, (e) => seen.push(e));
  frames.at(200);
  frames.at(150); // an out-of-order timestamp must not move it backwards either
  frames.at(216);
  assert.deepEqual(seen.slice(0, 2), [0, 0]);
  assert.ok(seen.every((e) => e >= 0 && e <= 1));
});

test("a busy moment slows the animation instead of skipping to the end", () => {
  const frames = fakeFrames();
  const seen = [];
  animate(500, (e) => seen.push(e));
  frames.at(0);
  frames.at(800); // the page was busy for 0.8 s, longer than the whole animation
  assert.equal(seen.length, 2);
  const oneStep = 1 - (1 - MAX_FRAME_STEP / 500) ** 3;
  assert.ok(Math.abs(seen[1] - oneStep) < 1e-12, `moved ${seen[1]}, expected ${oneStep}`);
  assert.ok(seen[1] < 1, "still moving, so the in-between values can be seen");
  for (let now = 816; frames.at(now); now += 16);
  assert.equal(seen.at(-1), 1);
});

test("a count of four passes through in-between numbers even if every frame is slow", () => {
  const frames = fakeFrames();
  const shown = [];
  animate(500, (e) => shown.push(Math.round(4 * e)));
  for (let now = 0; frames.at(now); now += 400);
  assert.equal(shown[0], 0);
  assert.equal(shown.at(-1), 4);
  assert.ok(shown.some((n) => n > 0 && n < 4), `shown ${shown.join(", ")}`);
});

test("stopping an animation cancels its next frame", () => {
  const frames = fakeFrames();
  const seen = [];
  const stop = animate(500, (e) => seen.push(e));
  frames.at(0);
  stop();
  assert.equal(frames.cancelled, 1);
  assert.equal(frames.at(16), false);
  assert.deepEqual(seen, [0]);
});
