// Where each record sits in the Prediction field.
//
// Position comes only from the record's real byte counts: bytes sent from left to right and
// bytes received from bottom to top. It never depends on the model, so switching models
// keeps every mark in place. Positive counts use a log10 scale (each step is ten times more
// bytes) between whole powers of ten; zero can't go on a log scale, so it has its own lane.

export const SMALL_LIMIT = 24; // up to this many records, marks are large and labelled

const round9 = (x) => Math.round(x * 1e9) / 1e9; // so log10(1000) is exactly 3

function axisRange(values) {
  const positives = values.filter((v) => v > 0);
  const hasZero = values.some((v) => v === 0);
  if (!positives.length) return { hasZero: true, hasPositive: false };
  const lo = Math.floor(round9(Math.log10(Math.min(...positives))));
  let hi = Math.ceil(round9(Math.log10(Math.max(...positives))));
  if (hi === lo) hi = lo + 1; // a single value still gets one decade of room
  return { hasZero, hasPositive: true, lo, hi };
}

const UNITS = ["B", "kB", "MB", "GB", "TB"];
export function formatDecade(power) {
  const unit = Math.min(Math.floor(power / 3), UNITS.length - 1);
  return `${10 ** (power - unit * 3)} ${UNITS[unit]}`;
}

// One axis: where zero sits, where the log scale runs, and which decades get a label.
function buildAxis(range, start, end, zeroLane, gap, inner, minLabelSpacing) {
  const direction = Math.sign(end - start); // x runs right (+1), y runs up the screen (-1)
  const zero = range.hasZero ? start + direction * (zeroLane / 2) : null;
  const scaleStart = start + direction * (range.hasZero ? zeroLane + gap : inner);
  const scaleEnd = end - direction * inner;
  const position = (value) => {
    if (value === 0) return zero;
    const t = (round9(Math.log10(value)) - range.lo) / (range.hi - range.lo);
    return scaleStart + t * (scaleEnd - scaleStart);
  };
  const ticks = [];
  if (range.hasPositive) {
    const decades = range.hi - range.lo;
    const perDecade = Math.abs(scaleEnd - scaleStart) / decades;
    const step = Math.max(1, Math.ceil(minLabelSpacing / perDecade));
    for (let power = range.lo; power <= range.hi; power += 1) {
      ticks.push({
        power,
        at: scaleStart + ((power - range.lo) / decades) * (scaleEnd - scaleStart),
        label: (power - range.lo) % step === 0 ? formatDecade(power) : null,
      });
    }
  }
  return { ...range, zero, scaleStart, scaleEnd, position, ticks };
}

/**
 * Lay out one file in a field of the given pixel size.
 * Records with identical byte counts in a small file are drawn side by side, centred on
 * their shared point, so each one can be selected (the zero lane is wide enough to hold
 * them without leaving it). In a large file every mark stays at its true position and
 * marks may overlap.
 */
export function layoutField(file, width, height) {
  const small = file.total <= SMALL_LIMIT;
  const radius = small ? 11 : 4.5;
  const sent = file.records.map((r) => Number(r.values.bytes_sent));
  const received = file.records.map((r) => Number(r.values.bytes_received));

  const narrow = width < 520;
  const plot = {
    left: narrow ? 52 : 66,
    right: width - (narrow ? 10 : 16),
    top: 26,
    bottom: height - 42,
  };
  const zeroLane = small ? (narrow ? 64 : 80) : 30; // a small file's lane holds marks side by side
  const gap = 12;
  const inner = radius + 10;

  const x = buildAxis(axisRange(sent), plot.left, plot.right, zeroLane, gap, inner, narrow ? 58 : 70);
  const y = buildAxis(axisRange(received), plot.bottom, plot.top, zeroLane, gap, inner, 30);

  const marks = new Map();
  file.records.forEach((record, index) => {
    marks.set(record.row, { cx: x.position(sent[index]), cy: y.position(received[index]) });
  });

  // Identical byte counts: spread the marks in row order, centred on the shared point.
  const groups = [];
  if (small) {
    const byValue = new Map();
    file.records.forEach((record, index) => {
      const key = `${sent[index]}|${received[index]}`;
      if (!byValue.has(key)) byValue.set(key, []);
      byValue.get(key).push(record.row);
    });
    const spacing = radius * 2 + 14;
    for (const [key, rows] of byValue) {
      if (rows.length < 2) continue;
      const [s, r] = key.split("|").map(Number);
      groups.push({ rows, sent: s, received: r });
      const anchor = marks.get(rows[0]);
      let left = anchor.cx - ((rows.length - 1) * spacing) / 2;
      left = Math.max(left, plot.left + radius + 4);
      left = Math.min(left, plot.right - radius - 4 - (rows.length - 1) * spacing);
      rows.forEach((row, i) => marks.set(row, { cx: left + i * spacing, cy: anchor.cy }));
    }
  }

  const distinctPairs = new Set(sent.map((s, i) => `${s}|${received[i]}`)).size;
  return { small, radius, width, height, plot, zeroLane, x, y, marks, groups, distinctPairs };
}

// Rows whose marks are within `reach` pixels of a point, nearest first.
export function rowsNear(layout, px, py, reach) {
  const found = [];
  for (const [row, mark] of layout.marks) {
    const distance = Math.hypot(mark.cx - px, mark.cy - py);
    if (distance <= reach) found.push({ row, distance });
  }
  return found.sort((a, b) => a.distance - b.distance || a.row - b.row).map((f) => f.row);
}
