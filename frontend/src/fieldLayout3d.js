// The 3-D Prediction field: where each record sits in a cube, and how the cube is drawn.
//
// The three axes are the three measurements every model reads:
//   x (left to right)   bytes sent
//   y (bottom to top)   bytes received
//   z (front to back)   duration in seconds
// Like the flat field, positions come only from the record's real values, never from the
// model, so switching models never moves a record. Each axis uses a log10 scale (each step
// is ten times the one before), and zero, which a log scale can't show, sits at the start.
// Everything here is plain maths, so it can be tested without a browser.

export const AXES = [
  { key: "x", column: "bytes_sent", name: "Bytes sent", unit: "bytes" },
  { key: "y", column: "bytes_received", name: "Bytes received", unit: "bytes" },
  { key: "z", column: "duration_seconds", name: "Duration", unit: "seconds" },
];

// Positions run from -1 to 1 on each axis. Zero sits just inside the start, then a gap,
// then the log scale.
const ZERO_AT = -0.9;
const SCALE_START = -0.62;
const SCALE_END = 0.95;

const round9 = (x) => Math.round(x * 1e9) / 1e9; // so log10(1000) is exactly 3

const BYTE_UNITS = ["B", "kB", "MB", "GB", "TB"];
export function formatPower(power, unit) {
  if (unit === "seconds") {
    const value = 10 ** power;
    return `${power < 0 ? value.toFixed(-power) : value.toLocaleString("en-US")} s`;
  }
  const index = Math.min(Math.floor(power / 3), BYTE_UNITS.length - 1);
  return `${10 ** (power - index * 3)} ${BYTE_UNITS[index]}`;
}

// Zero carries its unit, so a "0" near a corner of the cube can't be read as another axis's.
const zeroLabel = (unit) => (unit === "seconds" ? "0 s" : "0 B");

/** One axis of the cube for a list of values: where zero and each decade go. */
export function unitAxis(values, unit) {
  const positives = values.filter((v) => v > 0);
  const hasZero = values.some((v) => v === 0);
  if (!positives.length) {
    return { hasZero: true, hasPositive: false, position: () => ZERO_AT, ticks: [{ at: ZERO_AT, label: zeroLabel(unit), zero: true }] };
  }
  const lo = Math.floor(round9(Math.log10(Math.min(...positives))));
  let hi = Math.ceil(round9(Math.log10(Math.max(...positives))));
  if (hi === lo) hi = lo + 1; // a single value still gets one decade of room
  const start = hasZero ? SCALE_START : ZERO_AT;
  const position = (value) => (value === 0 ? ZERO_AT
    : start + ((round9(Math.log10(value)) - lo) / (hi - lo)) * (SCALE_END - start));
  const decades = hi - lo;
  const step = Math.max(1, Math.ceil(decades / 5)); // at most about six labels per axis
  const ticks = [];
  if (hasZero) ticks.push({ at: ZERO_AT, label: zeroLabel(unit), zero: true });
  for (let power = lo; power <= hi; power += 1) {
    ticks.push({ at: position(10 ** power), label: (power - lo) % step === 0 ? formatPower(power, unit) : null, zero: false });
  }
  return { hasZero, hasPositive: true, lo, hi, position, ticks };
}

/**
 * Every record's place in the cube. Records with identical values in all three
 * measurements share a point; in a small file they are listed in `groups` so the drawing
 * can set them side by side and the caption can say so.
 */
export function layoutCube(file) {
  const values = AXES.map(({ column }) => file.records.map((r) => Number(String(r.values[column]).trim())));
  const axes = AXES.map((axis, i) => ({ ...axis, ...unitAxis(values[i], axis.unit) }));
  const points = new Map();
  const byValue = new Map();
  file.records.forEach((record, index) => {
    const [sent, received, seconds] = values.map((list) => list[index]);
    // Duration runs from the front (short) to the back (long), so z is reversed.
    points.set(record.row, { x: axes[0].position(sent), y: axes[1].position(received), z: -axes[2].position(seconds) });
    const key = `${sent}|${received}|${seconds}`;
    if (!byValue.has(key)) byValue.set(key, []);
    byValue.get(key).push(record.row);
  });
  const groups = [...byValue.values()].filter((rows) => rows.length > 1);
  return { axes, points, groups, distinct: byValue.size };
}

export const DEFAULT_VIEW = { yaw: -0.62, pitch: 0.38, zoom: 1 };
export const ZOOM_LIMITS = [1, 4];
export const PITCH_LIMITS = [-0.2, 1.35];
const CAMERA = 7; // distance from the cube's centre: far enough that perspective stays gentle

const clamp = (value, low, high) => Math.max(low, Math.min(value, high));

export function clampView(view) {
  return {
    yaw: view.yaw,
    pitch: clamp(view.pitch, ...PITCH_LIMITS),
    zoom: clamp(view.zoom, ...ZOOM_LIMITS),
  };
}

// Turn the cube (yaw around the vertical axis, then pitch towards the viewer) and apply
// perspective. Returns screen-plane coordinates around 0 and a depth (larger is nearer).
export function rotate(point, { yaw, pitch }) {
  const [cy, sy, cp, sp] = [Math.cos(yaw), Math.sin(yaw), Math.cos(pitch), Math.sin(pitch)];
  const x1 = point.x * cy + point.z * sy;
  const z1 = -point.x * sy + point.z * cy;
  const y2 = point.y * cp - z1 * sp;
  const z2 = point.y * sp + z1 * cp;
  const scale = CAMERA / (CAMERA - z2);
  return { u: x1 * scale, v: y2 * scale, depth: z2, scale };
}

/**
 * A function from cube coordinates to pixels for a drawing of the given size. When zoomed
 * in, the view closes in on `focus` (usually the selected record), which stays where it was
 * on the screen, the way a map zooms towards the point under the cursor.
 */
export function makeProjector(view, width, height, focus = null) {
  // A tilted cube with its edge labels is about 3.5 radii tall, so this keeps it all in view.
  const radius = Math.min(width * 0.27, height * 0.28);
  const cx = width / 2;
  const cy = height * 0.45;
  const f = focus ? rotate(focus, view) : { u: 0, v: 0 };
  const pull = 1 - 1 / view.zoom; // 0 at no zoom, towards 1 when far in
  const fu = f.u * pull;
  const fv = f.v * pull;
  return (point) => {
    const p = rotate(point, view);
    return {
      x: cx + radius * view.zoom * (p.u - fu),
      y: cy - radius * view.zoom * (p.v - fv),
      depth: p.depth,
      scale: p.scale,
    };
  };
}

// For each axis, the side of the cube (-1 or 1) that is further from the viewer. The walls
// and grid are drawn there, behind the records, as in most 3-D charts.
export function farSides(view) {
  const depthOf = (point) => rotate(point, view).depth;
  return {
    x: depthOf({ x: 1, y: 0, z: 0 }) > depthOf({ x: -1, y: 0, z: 0 }) ? -1 : 1,
    y: depthOf({ x: 0, y: 1, z: 0 }) > depthOf({ x: 0, y: -1, z: 0 }) ? -1 : 1,
    z: depthOf({ x: 0, y: 0, z: 1 }) > depthOf({ x: 0, y: 0, z: -1 }) ? -1 : 1,
  };
}

// The screen box a text label covers. A label is { x, y, width, anchor }: x is where its
// text is anchored ("start", "middle" or "end") and y the middle of the line, in pixels.
function labelBox(label, height, gap) {
  const left = label.anchor === "end" ? label.x - label.width
    : label.anchor === "middle" ? label.x - label.width / 2 : label.x;
  return { left: left - gap, right: left + label.width + gap, top: label.y - height / 2 - gap, bottom: label.y + height / 2 + gap };
}

const overlaps = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;

/**
 * Which tick labels to draw. Where an axis points away from the viewer its decades crowd
 * together and their labels would pile up. `axes` holds each axis's labels from zero
 * upwards (zero has `zero: true`). For each axis in turn, zero is kept if it fits, then the
 * decades are thinned with one regular step (every decade, every second, every third…, the
 * smallest that fits), so the labels that remain are evenly spaced on the ten-times scale.
 * Labels of the same axis need `gap` pixels between them; labels of different axes and the
 * `fixed` labels (the axis titles) need `apart` pixels, so two axes never seem to run
 * together. Grid lines still show every decade.
 */
export function spreadLabels(fixed, axes, height = 14, gap = 2, apart = 8) {
  const others = fixed.map((label) => labelBox(label, height, apart));
  const kept = [];
  for (const labels of axes) {
    const fits = (chosen) => chosen.every((label, i) => {
      const box = labelBox(label, height, gap);
      return !others.some((other) => overlaps(box, other))
        && !chosen.slice(0, i).some((earlier) => overlaps(box, labelBox(earlier, height, gap)));
    });
    const zero = labels.filter((label) => label.zero && fits([label]));
    const decades = labels.filter((label) => !label.zero);
    let chosen = zero;
    search: for (let step = 1; step <= decades.length; step += 1) {
      for (let offset = 0; offset < step; offset += 1) {
        const pick = [...zero, ...decades.filter((_, i) => i % step === offset)];
        if (fits(pick)) {
          chosen = pick;
          break search;
        }
      }
    }
    kept.push(...chosen);
    others.push(...chosen.map((label) => labelBox(label, height, apart)));
  }
  return kept;
}

// Rows whose drawn marks are within `reach` pixels of a point, nearest first.
export function rowsNearPoint(screen, px, py, reach) {
  const found = [];
  for (const [row, mark] of screen) {
    const distance = Math.hypot(mark.x - px, mark.y - py);
    if (distance <= reach) found.push({ row, distance });
  }
  return found.sort((a, b) => a.distance - b.distance || a.row - b.row).map((f) => f.row);
}
