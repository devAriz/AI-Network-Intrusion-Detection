import { useEffect, useId, useMemo, useRef, useState } from "react";
import { ChevronsDown, ChevronsUp, RotateCcw, RotateCw, Scan, ZoomIn, ZoomOut } from "lucide-react";
import {
  AXES, clampView, DEFAULT_VIEW, farSides, layoutCube, makeProjector, rowsNearPoint, spreadLabels,
  ZOOM_LIMITS,
} from "../fieldLayout3d.js";
import { COLUMN_LABELS, formatCell, formatCount, listInWords } from "../overview.js";
import { animate } from "../motion.js";
import { useElementSize } from "../useWidth.js";
import MarkPicker from "./MarkPicker.jsx";
import "../cube.css";

const diamond = (r) => `M0 ${-r} L${r} 0 L0 ${r} L${-r} 0 Z`;
// Not motion.js's prefersCalm, which treats a failing browser call as "keep still": here a
// failure means the 3-D view can't work, and FallbackBoundary then shows the flat view.
const calm = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const ZERO_EDGE = -0.76; // where the zero band ends on each axis (between zero and the scale)
const TURN = 0.35; // radians per button press (about 20 degrees)

// The corners of a rectangle in one plane of the cube, as a closed SVG path.
function planePath(project, corners) {
  return corners.map((c, i) => {
    const p = project(c);
    return `${i ? "L" : "M"}${p.x.toFixed(1)} ${p.y.toFixed(1)}`;
  }).join(" ") + " Z";
}

function linePath(project, a, b) {
  const p = project(a);
  const q = project(b);
  return `M${p.x.toFixed(1)} ${p.y.toFixed(1)} L${q.x.toFixed(1)} ${q.y.toFixed(1)}`;
}

// The far walls, their zero bands and decade grid lines, and the tick labels on the edges
// nearest the viewer. Axis order: x = bytes sent, y = bytes received, z = duration (z is
// stored reversed so short durations sit at the front).
// Keep a label inside the drawing: estimate its width and slide it in from the edge.
function fitLabel(p, text, anchor, width, charWidth) {
  const w = text.length * charWidth;
  const left = anchor === "end" ? p.x - w : anchor === "middle" ? p.x - w / 2 : p.x;
  const shift = Math.max(4 - left, Math.min(0, width - 4 - (left + w)));
  return p.x + shift;
}

const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

// Where to write each record's ID in a small file: above its mark if there is room, else to
// the right, left or below; left out if every spot would cover another mark or label.
function placeIds(order, file, radius, blocked, width, height) {
  const marks = order.map(([row, m]) => {
    const r = radius * m.scale + 2;
    return { row, box: { x: m.x - r, y: m.y - r, w: 2 * r, h: 2 * r } };
  });
  const taken = [...blocked]; // e.g. the selection label and the selected mark
  const places = new Map();
  for (const [row, m] of [...order].reverse()) { // nearest first: they get the best spots
    const text = String(file.records[row - 1].id ?? row);
    const w = text.length * 8 + 4;
    const h = 15;
    const r = radius * m.scale;
    const options = [
      { x: m.x - w / 2, y: m.y - r - 6 - h },
      { x: m.x + r + 5, y: m.y - h / 2 },
      { x: m.x - r - 5 - w, y: m.y - h / 2 },
      { x: m.x - w / 2, y: m.y + r + 5 },
    ];
    const fit = options.map((o) => ({ ...o, w, h })).find((box) =>
      box.x >= 2 && box.y >= 2 && box.x + w <= width - 2 && box.y + h <= height - 2
      && !taken.some((t) => overlaps(box, t))
      && !marks.some((other) => other.row !== row && overlaps(box, other.box)));
    if (fit) {
      taken.push(fit);
      places.set(row, { x: fit.x + w / 2, y: fit.y + h - 3, text });
    }
  }
  return places;
}

function Frame({ cube, project, sides, center, width }) {
  const [X, Y, Z] = [sides.x, sides.y, sides.z];
  const [ax, ay, az] = cube.axes;
  const zAt = (t) => -t; // duration positions are mirrored (see layoutCube)
  const walls = [
    [[X, -1, -1], [X, 1, -1], [X, 1, 1], [X, -1, 1]],
    [[-1, Y, -1], [1, Y, -1], [1, Y, 1], [-1, Y, 1]],
    [[-1, -1, Z], [1, -1, Z], [1, 1, Z], [-1, 1, Z]],
  ].map((corners) => corners.map(([x, y, z]) => ({ x, y, z })));
  const bands = [];
  const P = (x, y, z) => ({ x, y, z });
  if (ax.hasZero && ax.hasPositive) {
    bands.push([P(-1, Y, -1), P(ZERO_EDGE, Y, -1), P(ZERO_EDGE, Y, 1), P(-1, Y, 1)]);
    bands.push([P(-1, -1, Z), P(ZERO_EDGE, -1, Z), P(ZERO_EDGE, 1, Z), P(-1, 1, Z)]);
  }
  if (ay.hasZero && ay.hasPositive) {
    bands.push([P(X, -1, -1), P(X, ZERO_EDGE, -1), P(X, ZERO_EDGE, 1), P(X, -1, 1)]);
    bands.push([P(-1, -1, Z), P(1, -1, Z), P(1, ZERO_EDGE, Z), P(-1, ZERO_EDGE, Z)]);
  }
  if (az.hasZero && az.hasPositive) {
    bands.push([P(-1, Y, 1), P(1, Y, 1), P(1, Y, -ZERO_EDGE), P(-1, Y, -ZERO_EDGE)]);
    bands.push([P(X, -1, 1), P(X, 1, 1), P(X, 1, -ZERO_EDGE), P(X, -1, -ZERO_EDGE)]);
  }
  const lines = [];
  for (const t of ax.ticks) {
    lines.push({ key: `fx${t.at}`, zero: t.zero, d: linePath(project, P(t.at, Y, -1), P(t.at, Y, 1)) });
    lines.push({ key: `bx${t.at}`, zero: t.zero, d: linePath(project, P(t.at, -1, Z), P(t.at, 1, Z)) });
  }
  for (const t of ay.ticks) {
    lines.push({ key: `sy${t.at}`, zero: t.zero, d: linePath(project, P(X, t.at, -1), P(X, t.at, 1)) });
    lines.push({ key: `by${t.at}`, zero: t.zero, d: linePath(project, P(-1, t.at, Z), P(1, t.at, Z)) });
  }
  for (const t of az.ticks) {
    lines.push({ key: `fz${t.at}`, zero: t.zero, d: linePath(project, P(-1, Y, zAt(t.at)), P(1, Y, zAt(t.at))) });
    lines.push({ key: `sz${t.at}`, zero: t.zero, d: linePath(project, P(X, -1, zAt(t.at)), P(X, 1, zAt(t.at))) });
  }
  // Labels sit just outside the edges nearest the viewer.
  const out = 1.13;
  const anchor = (p) => (Math.abs(p.x - center.x) < 12 ? "middle" : p.x < center.x ? "end" : "start");
  const tickLabels = (axis, name, at, middle = false) => axis.ticks.filter((t) => t.label)
    .map((t) => ({ key: `l${name}${t.at}`, p: project(at(t.at)), text: t.label, zero: t.zero, middle }));
  const labelsByAxis = [
    tickLabels(ax, "x", (t) => P(t, Y * out, -Z * out), true),
    tickLabels(ay, "y", (t) => P(-X * out, t, Z)),
    tickLabels(az, "z", (t) => P(-X * out, Y * out, zAt(t))),
  ];
  const titles = [
    { key: "tx", p: project(P(0, Y * 1.34, -Z * 1.34)), text: AXES[0].name },
    { key: "ty", p: project(P(-X * 1.08, 1.2, Z)), text: AXES[1].name },
    { key: "tz", p: project(P(-X * 1.36, Y * 1.34, 0)), text: AXES[2].name },
  ];
  // Final screen positions (slid inside the drawing), then leave out tick labels that
  // would overlap a title or another label.
  const place = (l, a, charWidth) => ({
    key: l.key, text: l.text, zero: l.zero, anchor: a, y: l.p.y,
    x: fitLabel(l.p, l.text, a, width, charWidth), width: l.text.length * charWidth,
  });
  const placedTitles = titles.map((t) => place(t, anchor(t.p), 8.4));
  const placedTicks = spreadLabels(placedTitles,
    labelsByAxis.map((labels) => labels.map((l) => place(l, l.middle ? "middle" : anchor(l.p), 7.4))));
  return (
    <g className="cube-frame" aria-hidden="true">
      {walls.map((corners, i) => <path key={`w${i}`} className="cube-wall" d={planePath(project, corners)} />)}
      {bands.map((corners, i) => <path key={`z${i}`} className="cube-zero" d={planePath(project, corners)} />)}
      {lines.map((l) => <path key={l.key} className={l.zero ? "cube-grid is-zero" : "cube-grid"} d={l.d} />)}
      {placedTicks.map((l) => (
        <text key={l.key} className="tick" x={l.x} y={l.y + 4} textAnchor={l.anchor}>{l.text}</text>
      ))}
      {placedTitles.map((t) => (
        <text key={t.key} className="axis-title" x={t.x} y={t.y + 4} textAnchor={t.anchor}>{t.text}</text>
      ))}
    </g>
  );
}

/**
 * The 3-D Prediction field: one mark per record in a cube of bytes sent (left to right),
 * bytes received (bottom to top) and duration (front to back). Drag, the buttons or
 * Shift + arrow keys turn it; arrow keys move between records, as in the flat view.
 */
export default function PredictionCube({ file, result, selectedRow, onSelect, change }) {
  const boxRef = useRef(null);
  const stageRef = useRef(null);
  const { width, height } = useElementSize(boxRef);
  const base = useId().replace(/:/g, "");
  const markId = `cube${base}`;
  const amber = `cubeamber${base}`;
  const cube = useMemo(() => layoutCube(file), [file]);
  const small = file.total <= 24;
  const predictions = result.predictions;

  // The view starts turned a little and settles into place, unless motion is reduced.
  const [view, setView] = useState(() => (calm() ? DEFAULT_VIEW : { ...DEFAULT_VIEW, yaw: DEFAULT_VIEW.yaw + 0.9, pitch: 0.14 }));
  const stopFrames = useRef(() => {});
  const viewRef = useRef(view);
  viewRef.current = view;
  function stopMotion() {
    stopFrames.current();
  }
  function animateTo(target, ms = 260) {
    stopMotion();
    const goal = clampView(target);
    if (calm()) {
      setView(goal);
      return;
    }
    const from = viewRef.current;
    // Progress always runs from 0 to 1 (see motion.js), so the view never swings past
    // where it started or where it is going.
    stopFrames.current = animate(ms, (e) => setView({
      yaw: from.yaw + (goal.yaw - from.yaw) * e,
      pitch: from.pitch + (goal.pitch - from.pitch) * e,
      zoom: from.zoom + (goal.zoom - from.zoom) * e,
    }));
  }
  useEffect(() => {
    if (!calm()) animateTo(DEFAULT_VIEW, 1200);
    return stopMotion;
  }, []); // eslint-disable-line react-hooks/exhaustive-deps -- once per file (the parent remounts on a new file)

  const [hover, setHover] = useState(null);
  const [picker, setPicker] = useState(null);
  const drag = useRef(null);

  const focus = selectedRow ? cube.points.get(selectedRow) : null;
  const project = useMemo(() => (width ? makeProjector(view, width, height, focus) : null), [view, width, height, focus]);
  const sides = farSides(view);

  // Where each mark is drawn. In a small file, records with identical values are set side
  // by side so each can be seen and selected.
  const screen = new Map();
  if (project) {
    for (const [row, point] of cube.points) screen.set(row, project(point));
    if (small) {
      for (const rows of cube.groups) {
        const anchor = screen.get(rows[0]);
        rows.forEach((row, i) => screen.set(row, { ...anchor, x: anchor.x + (i - (rows.length - 1) / 2) * 24 }));
      }
    }
  }
  const order = [...screen.entries()].sort((a, b) => a[1].depth - b[1].depth || a[0] - b[0]);
  const radius = small ? 10 : 4.2;
  const center = project ? project({ x: 0, y: 0, z: 0 }) : { x: 0, y: 0 };
  const floorOf = (row) => project({ ...cube.points.get(row), y: sides.y });

  function localPoint(event) {
    const box = event.currentTarget.getBoundingClientRect();
    return [event.clientX - box.left, event.clientY - box.top];
  }

  function select(row) {
    if (picker) stageRef.current?.focus({ preventScroll: true });
    setPicker(null);
    onSelect(row);
  }

  function pick(event, px, py) {
    const reach = small ? 24 : event.pointerType === "touch" ? 22 : 10;
    const rows = rowsNearPoint(screen, px, py, reach);
    if (rows.length === 0) setPicker(null);
    else if (rows.length === 1 || small) select(rows[0]);
    else setPicker({ x: px, y: py, rows: [...rows].sort((a, b) => a - b) });
  }

  function onPointerDown(event) {
    if (event.button !== 0) return;
    stopMotion();
    drag.current = { x: event.clientX, y: event.clientY, view: viewRef.current, moved: false, touch: event.pointerType === "touch" };
    event.currentTarget.setPointerCapture(event.pointerId);
  }

  function onPointerMove(event) {
    const d = drag.current;
    if (d) {
      const dx = event.clientX - d.x;
      const dy = event.clientY - d.y;
      if (!d.moved && Math.abs(dx) + Math.abs(dy) > 5) d.moved = true;
      // A finger only turns the cube sideways, so scrolling the page up and down still works.
      if (d.moved) setView(clampView({ ...d.view, yaw: d.view.yaw + dx * 0.009, pitch: d.touch ? d.view.pitch : d.view.pitch + dy * 0.007 }));
      return;
    }
    const [px, py] = localPoint(event);
    setHover(rowsNearPoint(screen, px, py, small ? 24 : 10)[0] ?? null);
  }

  function onPointerUp(event) {
    const d = drag.current;
    drag.current = null;
    if (d && !d.moved) {
      const [px, py] = localPoint(event);
      pick(event, px, py);
    }
  }

  function turn(dYaw, dPitch) {
    const v = viewRef.current;
    animateTo({ ...v, yaw: v.yaw + dYaw, pitch: v.pitch + dPitch });
  }
  function zoom(factor) {
    const v = viewRef.current;
    animateTo({ ...v, zoom: v.zoom * factor });
  }

  function onKeyDown(event) {
    if (event.key === "Escape" && picker) {
      setPicker(null);
      event.preventDefault();
      return;
    }
    if (event.shiftKey && event.key.startsWith("Arrow")) {
      event.preventDefault();
      const turns = { ArrowLeft: [-TURN, 0], ArrowRight: [TURN, 0], ArrowUp: [0, TURN / 1.5], ArrowDown: [0, -TURN / 1.5] };
      turn(...turns[event.key]);
      return;
    }
    if (event.key === "+" || event.key === "=") { event.preventDefault(); zoom(1.4); return; }
    if (event.key === "-") { event.preventDefault(); zoom(1 / 1.4); return; }
    if (event.key === "0") { event.preventDefault(); animateTo(DEFAULT_VIEW); return; }
    const steps = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1, PageDown: 10, PageUp: -10 };
    let next = null;
    if (event.key in steps) next = selectedRow + steps[event.key];
    if (event.key === "Home") next = 1;
    if (event.key === "End") next = file.total;
    if (next === null) return;
    event.preventDefault();
    select(Math.min(file.total, Math.max(1, next)));
  }

  const selected = screen.get(selectedRow);
  const selectedRecord = file.records[selectedRow - 1];
  const hovered = hover && hover !== selectedRow ? hover : null;
  const tipRow = hovered ?? null;
  const tipMark = tipRow ? screen.get(tipRow) : null;
  const atMin = view.zoom <= ZOOM_LIMITS[0] + 1e-6;
  const atMax = view.zoom >= ZOOM_LIMITS[1] - 1e-6;
  const label = selected && selectedRecord ? `Row ${selectedRecord.row}${selectedRecord.id ? `, ${selectedRecord.id}` : ""}` : "";
  const labelWidth = label.length * 8.2 + 20;
  const labelBox = selected && {
    x: Math.max(6, Math.min(selected.x + 16, width - labelWidth - 6)),
    y: Math.max(6, Math.min(selected.y - 46, height - 32)),
  };
  const ids = small && project && labelBox
    ? placeIds(order.filter(([row]) => row !== selectedRow), file, radius,
      [
        { x: labelBox.x - 4, y: labelBox.y - 4, w: labelWidth + 8, h: 34 },
        { x: selected.x - 2.2 * radius, y: selected.y - 2.2 * radius, w: 4.4 * radius, h: 4.4 * radius },
      ], width, height)
    : new Map();

  return (
    <figure className="field cube" aria-labelledby={`${base}-title`}>
      <figcaption className="visually-hidden" id={`${base}-title`}>Prediction field in three dimensions</figcaption>
      <div className="field-box" ref={boxRef}>
        {project && (
          <>
            <div ref={stageRef}
              className="field-stage cube-stage"
              role="listbox"
              tabIndex={0}
              aria-label={`3-D prediction field: ${formatCount(file.total)} records by bytes sent, bytes received and duration. Arrow keys move between records; Shift and an arrow key turn the view; plus and minus zoom.`}
              aria-activedescendant={`${markId}-${selectedRow}`}
              onKeyDown={onKeyDown}
            >
              <svg width={width} height={height} className="field-svg cube-svg"
                onPointerDown={onPointerDown} onPointerMove={onPointerMove} onPointerUp={onPointerUp}
                onPointerCancel={() => { drag.current = null; }} onPointerLeave={() => setHover(null)}>
                <defs>
                  <radialGradient id={`${base}glow`} cx="50%" cy="38%" r="70%">
                    <stop offset="0" stopColor="#1c5788" stopOpacity="0.58" />
                    <stop offset="0.65" stopColor="#142f4c" stopOpacity="0.4" />
                    <stop offset="1" stopColor="#0b1119" stopOpacity="0" />
                  </radialGradient>
                  <linearGradient id={amber} x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0" stopColor="#ffd27a" />
                    <stop offset="0.55" stopColor="#f4b44f" />
                    <stop offset="1" stopColor="#c98500" />
                  </linearGradient>
                </defs>
                <rect width={width} height={height} fill={`url(#${base}glow)`} />
                <Frame cube={cube} project={project} sides={sides} center={center} width={width} />

                {/* Drop lines tie each mark to the floor, which shows its depth. In a large
                    file only the selected and pointed-at records get one. */}
                <g className="drops" aria-hidden="true">
                  {order.filter(([row]) => small || row === selectedRow || row === hovered).map(([row, m]) => {
                    const f = floorOf(row);
                    const dx = m.x - project(cube.points.get(row)).x; // keep side-by-side offsets
                    return (
                      <g key={row} className={row === selectedRow ? "drop is-selected" : "drop"}>
                        <line x1={m.x} y1={m.y} x2={f.x + dx} y2={f.y} />
                        <ellipse cx={f.x + dx} cy={f.y} rx={radius * f.scale} ry={radius * f.scale * 0.38} />
                      </g>
                    );
                  })}
                </g>

                <g className={small ? "marks is-small" : "marks is-large"}>
                  {order.map(([row, m]) => {
                    const record = file.records[row - 1];
                    const label = predictions[row - 1];
                    const size = m.scale * (view.zoom > 1 ? view.zoom ** 0.3 : 1);
                    // Nearer marks are a little brighter, to show depth. In a small file the far
                    // ones stay almost as bright, so a dimmer diamond never looks "less suspicious".
                    const near = Math.max(0, Math.min(1, (m.depth + 1.2) / 2.4));
                    const fade = small ? 0.85 + 0.15 * near : 0.55 + 0.4 * near;
                    return (
                      <g key={row} id={`${markId}-${row}`} role="option" aria-selected={row === selectedRow ? "true" : "false"}
                        aria-label={`Data row ${row}${record.id ? `, ${record.id}` : ""}, predicted ${label}`}
                        className={`mark is-${label.toLowerCase()}${row === selectedRow ? " is-selected" : ""}`}
                        transform={`translate(${m.x.toFixed(1)} ${m.y.toFixed(1)}) scale(${size.toFixed(3)})`}
                        style={{ opacity: row === selectedRow ? 1 : fade }}>
                        <circle className="shape shape-normal" r={radius} />
                        <path className="shape shape-suspicious" d={diamond(radius * 1.3)} fill={small ? `url(#${amber})` : undefined} />
                      </g>
                    );
                  })}
                </g>

                {small && (
                  <g className="mark-ids" aria-hidden="true">
                    {[...ids].map(([row, place]) => (
                      <text key={row} className="mark-id" x={place.x} y={place.y} textAnchor="middle">{place.text}</text>
                    ))}
                  </g>
                )}

                {change && (
                  <g className="pulses" aria-hidden="true">
                    {change.rows.map(({ row }) => {
                      const m = screen.get(row);
                      return m && <circle key={`${change.token}-${row}`} className={`pulse is-${predictions[row - 1].toLowerCase()}`}
                        cx={m.x} cy={m.y} r={radius * m.scale + 2} />;
                    })}
                  </g>
                )}

                {selected && selectedRecord && (
                  <g className="selection" aria-hidden="true" key={selectedRow}>
                    <circle cx={selected.x} cy={selected.y} r={radius * selected.scale + (small ? 8 : 6)} className="halo" />
                    <g className="selection-label">
                      <line className="leader" x1={selected.x} y1={selected.y} x2={labelBox.x + 8} y2={labelBox.y + 26} />
                      <rect x={labelBox.x} y={labelBox.y} width={labelWidth} height={26} rx="6" />
                      <text x={labelBox.x + labelWidth / 2} y={labelBox.y + 18} textAnchor="middle">{label}</text>
                    </g>
                  </g>
                )}
              </svg>
            </div>
            {tipMark && (
              <div className="cube-tip" role="presentation" style={{
                left: Math.max(4, Math.min(tipMark.x + 14, width - 230)), top: Math.max(4, tipMark.y - 70),
              }}>
                <strong>Row {tipRow}{file.records[tipRow - 1].id ? `, ${file.records[tipRow - 1].id}` : ""}</strong>
                <span className={`tip-label is-${predictions[tipRow - 1].toLowerCase()}`}>{predictions[tipRow - 1]}</span>
                {AXES.map(({ column }) => (
                  <span key={column}>{COLUMN_LABELS[column]}: {formatCell(String(file.records[tipRow - 1].values[column]).trim())}</span>
                ))}
              </div>
            )}
            {picker && (
              <MarkPicker picker={picker} file={file} predictions={predictions} bounds={{ width, height }}
                onPick={select}
                onClose={(returnFocus) => {
                  setPicker(null);
                  if (returnFocus) stageRef.current?.focus();
                }} />
            )}
          </>
        )}
      </div>
      <div className="cube-controls" role="group" aria-label="Turn and zoom the 3-D view">
        <button type="button" className="icon-button" onClick={() => turn(-TURN, 0)} aria-label="Turn left"><RotateCcw size={17} aria-hidden="true" /></button>
        <button type="button" className="icon-button" onClick={() => turn(TURN, 0)} aria-label="Turn right"><RotateCw size={17} aria-hidden="true" /></button>
        <button type="button" className="icon-button" onClick={() => turn(0, TURN / 1.5)} aria-label="Tilt to look from above"><ChevronsDown size={17} aria-hidden="true" /></button>
        <button type="button" className="icon-button" onClick={() => turn(0, -TURN / 1.5)} aria-label="Tilt to look from the side"><ChevronsUp size={17} aria-hidden="true" /></button>
        <span className="cube-controls-gap" />
        <button type="button" className="icon-button" onClick={() => zoom(1 / 1.4)} disabled={atMin} aria-label="Zoom out"><ZoomOut size={17} aria-hidden="true" /></button>
        <button type="button" className="icon-button" onClick={() => zoom(1.4)} disabled={atMax} aria-label="Zoom in on the selected record"><ZoomIn size={17} aria-hidden="true" /></button>
        <button type="button" className="button button-quiet cube-reset" onClick={() => animateTo(DEFAULT_VIEW)}>
          <Scan size={16} aria-hidden="true" /> Reset view
        </button>
        <span className="cube-zoom" aria-live="polite">{view.zoom > 1.01 ? `Zoom ${view.zoom.toFixed(1)}×` : ""}</span>
      </div>
      <div className="field-caption">
        <p>
          <strong>Drag to turn. Select a mark or a table row to inspect it.</strong> Each step above zero
          multiplies the value by ten. Shaded bands separate zero from positive values.
          {small && " Nearer marks are drawn larger; size shows depth only."}
          {small && cube.groups.map((rows) => (
            <span key={rows.join("-")}> Rows {listInWords(rows.map(String))} have identical values, so they sit side by side.</span>
          ))}
        </p>
        <p className="cube-key-help">Use the arrow keys to select a record, Shift + arrows to turn, + or − to zoom and 0 to reset.</p>
        {!small && (
          <p>
            All {formatCount(file.total)} records are drawn at {formatCount(cube.distinct)} distinct points.
            Nearer marks are larger and brighter; that shows depth only, not how suspicious a record
            is. Zoom closes in on the selected record; click a crowded
            spot to choose a record.
          </p>
        )}
      </div>
    </figure>
  );
}
