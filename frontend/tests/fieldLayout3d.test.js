import assert from "node:assert/strict";
import test from "node:test";
import { DATASETS, getFile } from "../src/overview.js";
import {
  clampView, DEFAULT_VIEW, farSides, formatPower, layoutCube, makeProjector, rotate, rowsNearPoint,
  spreadLabels, unitAxis, ZOOM_LIMITS,
} from "../src/fieldLayout3d.js";

const close = (a, b, message) => assert.ok(Math.abs(a - b) < 1e-9, `${message}: ${a} is not ${b}`);

test("each axis puts zero first, then the decades in order, inside the cube", () => {
  const axis = unitAxis([0, 5, 320, 1200], "bytes");
  assert.equal(axis.hasZero, true);
  assert.equal(axis.lo, 0); // 5 bytes is in the 1-to-10 decade
  assert.equal(axis.hi, 4); // 1,200 bytes rounds up to 10 kB
  const zero = axis.position(0);
  const places = [1, 10, 100, 1000, 10000].map(axis.position);
  assert.ok(zero < places[0], "zero sits before the first decade");
  for (let i = 1; i < places.length; i += 1) assert.ok(places[i] > places[i - 1], "decades increase");
  for (const at of [zero, ...places]) assert.ok(at >= -1 && at <= 1, "every position is inside the cube");
  // Equal steps: each decade takes the same room (a log10 scale).
  close(places[2] - places[1], places[1] - places[0], "decade width");
  assert.deepEqual(axis.ticks.map((t) => t.label), ["0 B", "1 B", "10 B", "100 B", "1 kB", "10 kB"]);
  assert.equal(axis.ticks[0].zero, true);
});

test("an axis with only zeros, or one value, still draws correctly", () => {
  const zeros = unitAxis([0, 0, 0], "seconds");
  assert.equal(zeros.hasPositive, false);
  assert.deepEqual(zeros.ticks.map((t) => t.label), ["0 s"]);
  const single = unitAxis([100], "bytes");
  assert.equal(single.hasZero, false);
  assert.equal(single.hi - single.lo, 1, "a single value gets one decade of room");
  assert.ok(Number.isFinite(single.position(100)));
});

test("labels read naturally for bytes and seconds", () => {
  assert.equal(formatPower(0, "bytes"), "1 B");
  assert.equal(formatPower(3, "bytes"), "1 kB");
  assert.equal(formatPower(7, "bytes"), "10 MB");
  assert.equal(formatPower(-1, "seconds"), "0.1 s");
  assert.equal(formatPower(5, "seconds"), "100,000 s");
  // A wide range labels at most about six decades, so labels never crowd.
  const wide = unitAxis([1, 1e10], "bytes");
  assert.ok(wide.ticks.filter((t) => t.label).length <= 6);
});

test("records sit by their own values only, and identical records are grouped", () => {
  const file = getFile("demo_3");
  const cube = layoutCube(file);
  assert.equal(cube.points.size, file.total);
  // Rows 2 and 6 of the classroom demo are both 0 s, 0 bytes, 0 bytes.
  assert.deepEqual(cube.groups, [[2, 6]]);
  assert.deepEqual(cube.points.get(2), cube.points.get(6));
  assert.equal(cube.distinct, file.total - 1);
  // Row 1 sent 320 bytes and row 7 sent 1,032: more bytes sent is further right.
  assert.ok(cube.points.get(7).x > cube.points.get(1).x);
  // Row 1 received 1,200 bytes, row 4 received 15: more received is higher.
  assert.ok(cube.points.get(1).y > cube.points.get(4).y);
  // Row 4 lasted 4 s, row 1 0.5 s: longer is further back (smaller z, away from the viewer).
  assert.ok(cube.points.get(4).z < cube.points.get(1).z);
  for (const point of cube.points.values()) {
    for (const v of Object.values(point)) assert.ok(v >= -1 && v <= 1, "inside the cube");
  }
});

test("the layout is the same for every dataset whatever the model", () => {
  // layoutCube takes only the file, so a model can't move a record; check every dataset lays out.
  for (const { id } of DATASETS) {
    const file = getFile(id);
    const cube = layoutCube(file);
    assert.equal(cube.points.size, file.total, id);
    const counted = cube.groups.reduce((sum, rows) => sum + rows.length - 1, 0);
    assert.equal(cube.distinct, file.total - counted, `${id}: distinct points`);
  }
  assert.equal(layoutCube(getFile("sample")).distinct, 345);
});

test("the default view looks from the front, a little from above", () => {
  const sides = farSides(DEFAULT_VIEW);
  assert.equal(sides.y, -1, "the floor is the far side when looking from above");
  assert.equal(sides.z, -1, "the back wall is behind the records");
  // Turning half way round swaps which side wall is behind.
  assert.equal(farSides({ ...DEFAULT_VIEW, yaw: DEFAULT_VIEW.yaw + Math.PI }).x, -sides.x);
  // The front (short durations) is nearer the viewer than the back.
  assert.ok(rotate({ x: 0, y: 0, z: 1 }, DEFAULT_VIEW).depth > rotate({ x: 0, y: 0, z: -1 }, DEFAULT_VIEW).depth);
});

test("tilt and zoom stay within limits; turning is free", () => {
  assert.deepEqual(clampView({ yaw: 9, pitch: 5, zoom: 99 }), { yaw: 9, pitch: 1.35, zoom: ZOOM_LIMITS[1] });
  assert.deepEqual(clampView({ yaw: -9, pitch: -5, zoom: 0 }), { yaw: -9, pitch: -0.2, zoom: ZOOM_LIMITS[0] });
});

test("zooming keeps the selected record where it is on the screen", () => {
  const focus = layoutCube(getFile("demo_3")).points.get(4);
  const before = makeProjector(DEFAULT_VIEW, 800, 460, focus)(focus);
  for (const zoom of [1.4, 2, 4]) {
    const project = makeProjector({ ...DEFAULT_VIEW, zoom }, 800, 460, focus);
    const after = project(focus);
    close(after.x, before.x, `x at zoom ${zoom}`);
    close(after.y, before.y, `y at zoom ${zoom}`);
    // ...while everything else spreads out around it.
    const corner = project({ x: 1, y: 1, z: 1 });
    const corner1 = makeProjector(DEFAULT_VIEW, 800, 460, focus)({ x: 1, y: 1, z: 1 });
    assert.ok(Math.hypot(corner.x - after.x, corner.y - after.y) > Math.hypot(corner1.x - before.x, corner1.y - before.y));
  }
});

test("the whole cube fits the drawing at the default view", () => {
  for (const [width, height] of [[720, 432], [300, 300], [1000, 460]]) {
    const project = makeProjector(DEFAULT_VIEW, width, height);
    for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) {
      const p = project({ x, y, z });
      assert.ok(p.x > 0 && p.x < width && p.y > 0 && p.y < height, `corner ${x},${y},${z} in ${width}x${height}`);
    }
  }
});

test("clicks find the nearest marks first", () => {
  const screen = new Map([[1, { x: 10, y: 10 }], [2, { x: 14, y: 10 }], [3, { x: 100, y: 100 }]]);
  assert.deepEqual(rowsNearPoint(screen, 13, 10, 8), [2, 1]);
  assert.deepEqual(rowsNearPoint(screen, 50, 50, 8), []);
});

test("crowded tick labels are thinned evenly per axis, never overlapping each other or a title", () => {
  // Duration labels squeezed 10 px apart, as on a phone where that axis points away.
  // Each label is 14 px tall with a 2 px gap, so two need 18 px between their middles.
  const label = (text, y, extra = {}) => ({ key: text, text, x: 300, y, anchor: "start", width: text.length * 7.4, ...extra });
  const duration = [label("0 s", 200, { zero: true }),
    ...["1 s", "10 s", "100 s", "1,000 s"].map((text, i) => label(text, 190 - 10 * i))];
  assert.deepEqual(spreadLabels([], [duration]).map((l) => l.text), ["0 s", "10 s", "1,000 s"]);
  // Six decades with a title just below the first: the step stays regular (every second
  // decade), starting one later, instead of leaving uneven gaps.
  const decades = ["1 s", "10 s", "100 s", "1,000 s", "10,000 s", "100,000 s"].map((text, i) => label(text, 200 - 10 * i));
  const title = { x: 300, y: 215, anchor: "start", width: 60 };
  assert.deepEqual(spreadLabels([title], [decades]).map((l) => l.text), ["10 s", "1,000 s", "100,000 s"]);
  // Labels with room to spare are all kept, and end- and middle-anchored boxes are measured
  // from the right side.
  const roomy = ["1 B", "10 B", "100 B"].map((text, i) => ({ key: text, text, x: 100 + 60 * i, y: 50, anchor: "middle", width: 30 }));
  assert.equal(spreadLabels([], [roomy]).length, 3);
  const left = { text: "A", x: 100, y: 50, anchor: "end", width: 40 };
  const right = { text: "B", x: 103, y: 50, anchor: "start", width: 40 };
  assert.equal(spreadLabels([], [[left, right]]).length, 1, "boxes 60-100 and 103-143 are within the 2 px gap");
  assert.equal(spreadLabels([], [[left, { ...right, x: 106 }]]).length, 2);
  // Labels of different axes keep a wider distance, so two axes don't seem to run together.
  assert.deepEqual(spreadLabels([], [[left], [{ ...right, x: 106 }]]).map((l) => l.text), ["A"]);
  assert.deepEqual(spreadLabels([], [[left], [{ ...right, x: 112 }]]).map((l) => l.text), ["A", "B"]);
});
