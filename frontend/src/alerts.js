// Shared record helpers for Analyze CSV and Alerts.
// An "alert" is a record the model labelled Suspicious. Rows are numbered from 1 after the
// header, the same way predict_csv.py's error messages count them.

export const ALERT_PAGE_SIZE = 18;
const ID_COLUMN = /^(.*_)?id$/i; // e.g. connection_id or record_id, as in app.py

// Python's strip() also removes a few control characters (U+001C to U+001F and U+0085) that
// JavaScript's trim() keeps. Values are shown and ordered the way predict_csv.py reads them.
const PYTHON_SPACE = /^[\p{White_Space}\x1c-\x1f]+|[\p{White_Space}\x1c-\x1f]+$/gu;
export const stripLikePython = (text) => text.replace(PYTHON_SPACE, "");

// The server sends this extra information from serve_dashboard.py's current version.
export const hasAlertDetails = (result) =>
  typeof result.alerts_csv === "string" && Array.isArray(result.patterns) && Array.isArray(result.input_columns);

// Where things are in the analysed file: the columns the model read (positions found by
// predict_csv.py itself), an ID column if there is one, and every other column.
export function describeColumns(result) {
  const header = result.header.map(stripLikePython);
  const inputs = result.inputs.map((name, i) => ({ name, index: result.input_columns?.[i] ?? header.indexOf(name) }));
  const used = new Set(inputs.map(({ index }) => index));
  const idIndex = header.findIndex((name, index) => ID_COLUMN.test(name) && !used.has(index));
  const others = header
    .map((name, index) => ({ name, index }))
    .filter(({ index }) => !used.has(index) && index !== idIndex);
  return { header, used, inputs, idIndex, others };
}

// A cell as the model read it: surrounding spaces removed ("" if the column wasn't found).
export const inputText = (cells, index) => stripLikePython(cells[index] ?? "");

// Keep original CSV row numbers, even when filtering. A literal search can match
// any field (including IDs and notes) or the prediction, regardless of case.
export function visibleRows(result, suspiciousOnly = false, search = "") {
  const query = search.trim().toLowerCase();
  const rows = [];
  result.predictions.forEach((label, index) => {
    if (suspiciousOnly && label !== "Suspicious") return;
    if (query && !label.toLowerCase().includes(query) &&
        !result.rows[index].some((cell) => cell.toLowerCase().includes(query))) return;
    rows.push(index + 1);
  });
  return rows;
}

// The inspector always describes a row visible on the current page.
export function locateRow(rows, preferred, pageSize) {
  const index = Math.max(0, rows.indexOf(preferred));
  return { selectedRow: rows[index] ?? null, page: Math.floor(index / pageSize) };
}

// The orders the list can be shown in. Each sorts largest first; ties keep file order.
export const ORDERS = [
  { id: "file", label: "File order" },
  { id: "duration_seconds", label: "Longest duration first" },
  { id: "bytes_sent", label: "Most bytes sent first" },
  { id: "bytes_received", label: "Most bytes received first" },
];

export function orderAlerts(result, rows, order, columns) {
  const column = columns.inputs.find(({ name }) => name === order);
  if (!column) return rows;
  const value = (row) => Number(inputText(result.rows[row - 1], column.index));
  return [...rows].sort((a, b) => {
    const larger = (value(b) > value(a)) - (value(b) < value(a));
    return larger || a - b;
  });
}

/**
 * Alerts that gave the model exactly the same inputs, together. The server numbers each
 * row's inputs as predict_csv.py read them ("patterns"); the model always gives the same
 * inputs the same label, so each group is one pattern it flags. Largest group first.
 * Returns [{ rows: [row, ...] }, ...].
 */
export function groupAlerts(result, rows) {
  const groups = new Map();
  for (const row of rows) {
    const key = result.patterns ? result.patterns[row - 1] : row;
    if (!groups.has(key)) groups.set(key, { rows: [] });
    groups.get(key).rows.push(row);
  }
  return [...groups.values()].sort((a, b) => b.rows.length - a.rows.length || a.rows[0] - b.rows[0]);
}

// "rows 2, 6 and 7" / "rows 2, 6, 7, ... and 12 more"
export function rowList(rows, limit = 12) {
  if (rows.length === 1) return `row ${rows[0]}`;
  if (rows.length <= limit) return `rows ${rows.slice(0, -1).join(", ")} and ${rows[rows.length - 1]}`;
  return `rows ${rows.slice(0, limit).join(", ")} and ${rows.length - limit} more`;
}

// "1 alert" / "3 alerts"
export const plural = (n, one, many, format = String) => `${format(n)} ${n === 1 ? one : many}`;

// Filters on the traffic itself, using only the three measurements every model reads. They
// describe values, not causes: a record with nothing received is not "a scan", for example.
export const TRAFFIC_FILTERS = [
  { id: "silent", label: "No bytes either way", test: (v) => v.bytes_sent === 0 && v.bytes_received === 0 },
  { id: "no_reply", label: "Nothing received", test: (v) => v.bytes_received === 0 },
  { id: "instant", label: "Zero duration", test: (v) => v.duration_seconds === 0 },
  { id: "large", label: "10,000+ bytes", test: (v) => v.bytes_sent >= 10000 || v.bytes_received >= 10000 },
];
const MEASURED = ["duration_seconds", "bytes_sent", "bytes_received"];

// The three measurements of one row, as numbers, read from the columns the model read.
export function trafficValues(result, row, columns) {
  const values = {};
  for (const name of MEASURED) {
    const column = columns.inputs.find((input) => input.name === name);
    values[name] = column ? Number(inputText(result.rows[row - 1], column.index)) : NaN;
  }
  return values;
}

// Rows that pass every chosen filter (all of them, not any), in the order given.
export function filterTraffic(result, rows, filterIds, columns) {
  const chosen = TRAFFIC_FILTERS.filter((f) => filterIds.includes(f.id));
  if (chosen.length === 0) return rows;
  return rows.filter((row) => {
    const values = trafficValues(result, row, columns);
    return chosen.every((f) => f.test(values));
  });
}

// How many alerts each filter would keep on its own, for the counts on the filter buttons.
export function filterCounts(result, rows, columns) {
  const counts = Object.fromEntries(TRAFFIC_FILTERS.map((f) => [f.id, 0]));
  for (const row of rows) {
    const values = trafficValues(result, row, columns);
    for (const f of TRAFFIC_FILTERS) if (f.test(values)) counts[f.id] += 1;
  }
  return counts;
}
