import { useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { layoutField, rowsNear } from "../fieldLayout.js";
import { formatCount, listInWords } from "../overview.js";

function useWidth(ref) {
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) return undefined;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

// A diamond for Suspicious, so the two classes differ in shape as well as colour.
const diamond = (r) => `M0 ${-r} L${r} 0 L0 ${r} L${-r} 0 Z`;

function Mark({ record, mark, prediction, layout, ids, selected, idHidden }) {
  const r = layout.radius;
  const label = `Data row ${record.row}${record.id ? `, ${record.id}` : ""}, predicted ${prediction}`;
  return (
    <g
      id={`${ids.mark}-${record.row}`}
      className={`mark is-${prediction.toLowerCase()}${selected ? " is-selected" : ""}${idHidden ? " is-id-hidden" : ""}`}
      transform={`translate(${mark.cx} ${mark.cy})`}
      role="option"
      aria-selected={selected ? "true" : "false"}
      aria-label={label}
    >
      {layout.small && (
        <ellipse className="mark-shadow" cx="0" cy={r * 0.95} rx={r * 0.95} ry={r * 0.32} filter={`url(#${ids.blur})`} />
      )}
      <circle className="shape shape-normal" r={r} />
      <path
        className="shape shape-suspicious"
        d={diamond(r * 1.3)}
        fill={layout.small ? `url(#${ids.amber})` : undefined}
      />
      {layout.small && (
        <text className="mark-id" y={-r - 9} textAnchor="middle">
          {record.id ?? record.row}
        </text>
      )}
    </g>
  );
}

/**
 * The Prediction field: one mark per record, placed by its real byte counts.
 * Keyboard: one tab stop; arrow keys move through the records in row order.
 */
export default function PredictionField({ file, result, selectedRow, onSelect, change }) {
  const boxRef = useRef(null);
  const fieldRef = useRef(null);
  const pickerRef = useRef(null);
  const width = useWidth(boxRef);
  const base = useId().replace(/:/g, "");
  const ids = { mark: `mark${base}`, blur: `blur${base}`, amber: `amber${base}`, light: `light${base}`, shade: `shade${base}` };
  const [picker, setPicker] = useState(null); // { x, y, rows } when several marks share a spot
  useLayoutEffect(() => {
    if (picker) pickerRef.current?.querySelector("button")?.focus({ preventScroll: true });
  }, [picker]);
  const pointerType = useRef("mouse"); // a finger gets a larger reach than a mouse pointer

  // A small file gets a compact field so the table still starts on a laptop's first screen;
  // a large file gets more height to spread its many marks.
  const height = file.total <= 24
    ? Math.round(Math.min(290, Math.max(250, width * 0.4)))
    : Math.round(Math.min(360, Math.max(280, width * 0.46)));
  const layout = useMemo(() => (width ? layoutField(file, width, height) : null), [file, width, height]);
  const predictions = result.predictions;
  const prediction = (row) => predictions[row - 1];
  const selectedMark = layout?.marks.get(selectedRow);
  const selectedRecord = file.records[selectedRow - 1];
  const label = selectedMark && selectedRecord ? labelFor(layout, selectedMark, selectedRecord) : null;

  function selectAndClose(row) {
    if (picker) fieldRef.current?.focus({ preventScroll: true });
    setPicker(null);
    onSelect(row);
  }

  // Click or tap: select the nearest mark in reach. Empty space leaves the selection alone.
  function handleClick(event) {
    if (!layout) return;
    const box = event.currentTarget.getBoundingClientRect();
    const px = event.clientX - box.left;
    const py = event.clientY - box.top;
    const reach = layout.small ? 26 : pointerType.current === "touch" ? 22 : 10;
    const rows = rowsNear(layout, px, py, reach);
    if (rows.length === 0) {
      setPicker(null);
    } else if (rows.length === 1 || layout.small) {
      selectAndClose(rows[0]);
    } else {
      setPicker({ x: px, y: py, rows: [...rows].sort((a, b) => a - b) });
    }
  }

  function handleKeyDown(event) {
    const steps = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, PageDown: 10, PageUp: -10 };
    let next = null;
    if (event.key in steps) next = selectedRow + steps[event.key];
    if (event.key === "Home") next = 1;
    if (event.key === "End") next = file.total;
    if (event.key === "Escape" && picker) {
      setPicker(null);
      event.preventDefault();
      return;
    }
    if (next === null) return;
    event.preventDefault();
    selectAndClose(Math.min(file.total, Math.max(1, next)));
  }

  const caption = layout && (
    <div className="field-caption">
      <p>
        <strong>Select a mark or a table row to inspect it.</strong> Each mark is one record,
        placed by the bytes it sent and received. Each grid line is ten times the one before;
        zero has its own lane.
        {layout.groups.map((group) => (
          <span key={group.rows.join("-")}>
            {" "}Rows {listInWords(group.rows.map(String))} have identical byte counts, so they
            sit side by side.
          </span>
        ))}
      </p>
      {!layout.small && (
        <p>
          All {formatCount(file.total)} records are plotted at {formatCount(layout.distinctPairs)}{" "}
          distinct byte pairs. Marks can overlap, and flags are drawn on top where they do;
          click a crowded spot to choose a record.
        </p>
      )}
    </div>
  );

  return (
    <figure className="field" aria-labelledby={`${base}-title`}>
      <figcaption className="visually-hidden" id={`${base}-title`}>
        Prediction field
      </figcaption>
      <div className="field-box" ref={boxRef}>
        {layout && (
          <>
          <div ref={fieldRef}
            className="field-stage"
            role="listbox"
            tabIndex={0}
            aria-label={`Prediction field: ${formatCount(file.total)} records. Use the arrow keys to move between records.`}
            aria-activedescendant={`${ids.mark}-${selectedRow}`}
            onKeyDown={handleKeyDown}
          >
            <svg
              width={layout.width}
              height={layout.height}
              className="field-svg"
              onPointerDown={(event) => { pointerType.current = event.pointerType; }}
              onClick={handleClick}
            >
              <defs>
                <radialGradient id={ids.light} cx="24%" cy="14%" r="90%">
                  <stop offset="0" stopColor="#2a3c5c" stopOpacity="0.75" />
                  <stop offset="0.55" stopColor="#16223a" stopOpacity="0.35" />
                  <stop offset="1" stopColor="#0b1119" stopOpacity="0" />
                </radialGradient>
                <radialGradient id={ids.shade} cx="50%" cy="45%" r="75%">
                  <stop offset="0.6" stopColor="#000" stopOpacity="0" />
                  <stop offset="1" stopColor="#000" stopOpacity="0.38" />
                </radialGradient>
                <linearGradient id={ids.amber} x1="0" y1="0" x2="1" y2="1">
                  <stop offset="0" stopColor="#ecb24a" />
                  <stop offset="0.55" stopColor="#c98500" />
                  <stop offset="1" stopColor="#a86f00" />
                </linearGradient>
                <filter id={ids.blur} x="-50%" y="-100%" width="200%" height="300%">
                  <feGaussianBlur stdDeviation="2.4" />
                </filter>
              </defs>

              {/* The lit plate the records rest on */}
              <rect className="plate" x={layout.plot.left} y={layout.plot.top}
                width={layout.plot.right - layout.plot.left} height={layout.plot.bottom - layout.plot.top} rx="10" />
              <rect x={layout.plot.left} y={layout.plot.top} width={layout.plot.right - layout.plot.left}
                height={layout.plot.bottom - layout.plot.top} rx="10" fill={`url(#${ids.light})`} />
              <rect x={layout.plot.left} y={layout.plot.top} width={layout.plot.right - layout.plot.left}
                height={layout.plot.bottom - layout.plot.top} rx="10" fill={`url(#${ids.shade})`} />

              {/* Zero lanes */}
              {layout.x.zero !== null && (
                <rect className="zero-lane" x={layout.plot.left} y={layout.plot.top}
                  width={layout.zeroLane} height={layout.plot.bottom - layout.plot.top} rx="10" />
              )}
              {layout.y.zero !== null && (
                <rect className="zero-lane" x={layout.plot.left} y={layout.plot.bottom - layout.zeroLane}
                  width={layout.plot.right - layout.plot.left} height={layout.zeroLane} rx="10" />
              )}

              {/* Decade grid and labels */}
              {layout.x.ticks.map((tick) => (
                <g key={`x${tick.power}`}>
                  <line className="grid" x1={tick.at} x2={tick.at} y1={layout.plot.top + 6} y2={layout.plot.bottom - 6} />
                  {tick.label && (
                    <text className="tick" x={tick.at} y={layout.plot.bottom + 18} textAnchor="middle">{tick.label}</text>
                  )}
                </g>
              ))}
              {layout.y.ticks.map((tick) => (
                <g key={`y${tick.power}`}>
                  <line className="grid" x1={layout.plot.left + 6} x2={layout.plot.right - 6} y1={tick.at} y2={tick.at} />
                  {tick.label && (
                    <text className="tick" x={layout.plot.left - 10} y={tick.at + 5} textAnchor="end">{tick.label}</text>
                  )}
                </g>
              ))}
              {layout.x.zero !== null && (
                <text className="tick" x={layout.x.zero} y={layout.plot.bottom + 18} textAnchor="middle">0</text>
              )}
              {layout.y.zero !== null && (
                <text className="tick" x={layout.plot.left - 10} y={layout.y.zero + 5} textAnchor="end">0</text>
              )}
              <text className="axis-title" x={layout.plot.right} y={layout.height - 4} textAnchor="end">
                Bytes sent →
              </text>
              <text className="axis-title" x={layout.plot.left} y={layout.plot.top - 9} textAnchor="start">
                ↑ Bytes received
              </text>

              {/* One mark per record, always in row order so changes can animate in place */}
              <g className={layout.small ? "marks is-small" : "marks is-large"}>
                {file.records.map((record) => (
                  <Mark
                    key={record.row}
                    record={record}
                    mark={layout.marks.get(record.row)}
                    prediction={prediction(record.row)}
                    layout={layout}
                    ids={ids}
                    selected={record.row === selectedRow}
                    idHidden={Boolean(label?.covered.includes(record.row))}
                  />
                ))}
              </g>

              {/* In a large file, flagged records are repeated on top so overlapping blue
                  rings can't hide them. Each flag grows in when it appears. */}
              {!layout.small && (
                <g className="flag-layer" aria-hidden="true">
                  {file.records
                    .filter((record) => prediction(record.row) === "Suspicious")
                    .map((record) => {
                      const mark = layout.marks.get(record.row);
                      return (
                        <path
                          key={record.row}
                          className="flag"
                          transform={`translate(${mark.cx} ${mark.cy})`}
                          d={diamond(layout.radius * 1.3)}
                        />
                      );
                    })}
                </g>
              )}

              {/* A single pulse marks each record whose prediction a model switch changed */}
              {change && (
                <g className="pulses" aria-hidden="true">
                  {change.rows.map(({ row }) => {
                    const mark = layout.marks.get(row);
                    return (
                      <circle
                        key={`${change.token}-${row}`}
                        className={`pulse is-${prediction(row).toLowerCase()}`}
                        cx={mark.cx}
                        cy={mark.cy}
                        r={layout.radius + 2}
                      />
                    );
                  })}
                </g>
              )}

              {/* The selected record, drawn on top with a halo and its row number */}
              {selectedMark && selectedRecord && (
                <g className="selection" aria-hidden="true">
                  <circle cx={selectedMark.cx} cy={selectedMark.cy} r={layout.radius + (layout.small ? 8 : 6)} className="halo" />
                  <g className={`mark is-${prediction(selectedRow).toLowerCase()} is-copy`}
                    transform={`translate(${selectedMark.cx} ${selectedMark.cy})`}>
                    <circle className="shape shape-normal" r={layout.radius} />
                    <path className="shape shape-suspicious" d={diamond(layout.radius * 1.3)}
                      fill={layout.small ? `url(#${ids.amber})` : undefined} />
                  </g>
                  <SelectionLabel layout={layout} mark={selectedMark} label={label} />
                </g>
              )}
            </svg>

          </div>
            {picker && (
              <div ref={pickerRef}
                onKeyDown={(event) => {
                  if (event.key === "Escape") {
                    setPicker(null);
                    fieldRef.current?.focus();
                  }
                }}
                onBlur={(event) => {
                  if (!event.currentTarget.contains(event.relatedTarget)) setPicker(null);
                }}
                className="picker"
                role="dialog"
                aria-label={`${picker.rows.length} records at this spot`}
                style={{
                  left: Math.max(4, Math.min(picker.x + 12, layout.width - 260)),
                  top: Math.max(4, Math.min(picker.y + 12, layout.height - 230)),
                }}
              >
                <p className="picker-title">{picker.rows.length} records at this spot</p>
                <ul>
                  {picker.rows.map((row) => {
                    const record = file.records[row - 1];
                    return (
                      <li key={row}>
                        <button type="button" onClick={() => selectAndClose(row)}>
                          <span className={`shape-icon is-${prediction(row).toLowerCase()}`} aria-hidden="true" />
                          Row {row}
                          {record.id ? `, ${record.id}` : ""}: {prediction(row)}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            )}
          </>
        )}
      </div>
      {caption}
    </figure>
  );
}

const clamp = (value, low, high) => Math.max(low, Math.min(value, high));

// Find a spot for the selected record's label: inside the plate (never over the axis
// numbers), not covering another mark or its ID, as close to the mark as possible.
function placeLabel(layout, mark, row, w, h) {
  const p = layout.plot;
  const halo = layout.radius + (layout.small ? 8 : 6);
  const others = [...layout.marks.entries()].filter(([r]) => r !== row); // [row, mark] pairs
  const inside = (x, y) => x >= p.left + 4 && y >= p.top + 4 && x + w <= p.right - 4 && y + h <= p.bottom - 4;
  // Distance from point m to the leader line that would run from the mark to the label.
  const toLeader = (m, x, y) => {
    const ex = clamp(mark.cx, x, x + w) - mark.cx;
    const ey = clamp(mark.cy, y, y + h) - mark.cy;
    const t = clamp(((m.cx - mark.cx) * ex + (m.cy - mark.cy) * ey) / (ex * ex + ey * ey || 1), 0, 1);
    return Math.hypot(mark.cx + t * ex - m.cx, mark.cy + t * ey - m.cy);
  };
  // In a small file every mark has its ID printed just above it.
  const idBox = (m) => ({ left: m.cx - 18, right: m.cx + 18, top: m.cy - layout.radius - 24, bottom: m.cy - layout.radius - 4 });
  const overlapsBox = (b, x, y) => !(b.right < x || b.left > x + w || b.bottom < y || b.top > y + h);
  // The cost of a label at (x, y). Covering a mark, or a leader line crossing one, is never
  // acceptable (it could be read as that mark's label). Covering another mark's small ID is
  // a mild cost: that ID is hidden while the label shows.
  const cost = (x, y) => {
    let total = 0;
    const covered = [];
    for (const [r, m] of others) {
      if (!(m.cx + layout.radius + 3 < x || m.cx - layout.radius - 3 > x + w ||
        m.cy + layout.radius + 3 < y || m.cy - layout.radius - 3 > y + h)) total += 100;
      if (toLeader(m, x, y) < layout.radius + 5) total += 100;
      if (layout.small) {
        const b = idBox(m);
        if (overlapsBox(b, x, y)) { total += 1; covered.push(r); }
        if (toLeader({ cx: m.cx, cy: (b.top + b.bottom) / 2 }, x, y) < 14) total += 2;
      }
    }
    if (overlapsBox({ left: mark.cx - halo, right: mark.cx + halo, top: mark.cy - halo, bottom: mark.cy + halo }, x, y)) total += 100;
    return { total, covered };
  };
  let best = null;
  for (let step = 0; step < 8; step += 1) {
    const d = halo + 4 + step * 20;
    const k = d * 0.7;
    const spots = [
      [mark.cx - w / 2, mark.cy - d - h], // above, centred
      [mark.cx - 14, mark.cy - d - h], // above, running right
      [mark.cx - w + 14, mark.cy - d - h], // above, running left
      [mark.cx + d, mark.cy - h / 2], // right
      [mark.cx - d - w, mark.cy - h / 2], // left
      [mark.cx + k, mark.cy - k - h], // upper right
      [mark.cx - k - w, mark.cy - k - h], // upper left
      [mark.cx - w / 2, mark.cy + d], // below, centred
      [mark.cx - 14, mark.cy + d], // below, running right
      [mark.cx + k, mark.cy + k], // lower right
      [mark.cx - k - w, mark.cy + k], // lower left
    ];
    for (const [x, y] of spots) {
      if (!inside(x, y)) continue;
      const { total, covered } = cost(x, y);
      if (total === 0) return { x, y, halo, covered };
      if (!best || total < best.total) best = { x, y, total, covered };
    }
  }
  if (best) return { x: best.x, y: best.y, halo, covered: best.covered };
  return {
    x: clamp(mark.cx - w / 2, p.left + 4, p.right - 4 - w),
    y: clamp(mark.cy - halo - 4 - h, p.top + 4, p.bottom - 4 - h),
    halo,
    covered: [],
  };
}

// The selected record's label text and size, shared by the label and the ID hiding.
function labelFor(layout, mark, record) {
  const text = `Row ${record.row}${record.id ? `, ${record.id}` : ""}`;
  const w = text.length * 8.2 + 20;
  const h = 26;
  return { text, w, h, ...placeLabel(layout, mark, record.row, w, h) };
}

function SelectionLabel({ layout, mark, label }) {
  const { text, w, h, x, y, halo } = label;
  // A short leader line joins the label to its mark when the label had to move away.
  const nx = clamp(mark.cx, x, x + w);
  const ny = clamp(mark.cy, y, y + h);
  const distance = Math.hypot(nx - mark.cx, ny - mark.cy);
  const leader = distance > halo + 8 && {
    x1: mark.cx + ((nx - mark.cx) / distance) * halo,
    y1: mark.cy + ((ny - mark.cy) / distance) * halo,
    x2: nx,
    y2: ny,
  };
  return (
    <g className="selection-label">
      {leader && <line className="leader" {...leader} />}
      <rect x={x} y={y} width={w} height={h} rx="6" />
      <text x={x + w / 2} y={y + 18} textAnchor="middle">{text}</text>
    </g>
  );
}
