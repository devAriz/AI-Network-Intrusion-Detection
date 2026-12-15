import { describeColumns, inputText } from "./alerts.js";

// These three numeric measurements are shared by all four models.
export const TRAFFIC_COLUMNS = ["duration_seconds", "bytes_sent", "bytes_received"];

export const ALERT_FILTERS = [
  { id: "all", label: "All alerts" },
  { id: "empty", label: "No bytes either way" },
  { id: "no-reply", label: "No bytes received" },
  { id: "reply", label: "Some bytes received" },
  { id: "instant", label: "Zero duration" },
  { id: "lasting", label: "Positive duration" },
];

function inputPositions(columns) {
  return Object.fromEntries(columns.inputs.map(({ name, index }) => [name, index]));
}

// Filter only the already matched alerts, keeping their original CSV row numbers.
export function filterAlerts(result, rows, columns, filter) {
  if (filter === "all") return rows;
  const positions = inputPositions(columns);
  return rows.filter((row) => {
    const cells = result.rows[row - 1];
    const value = (name) => Number(inputText(cells, positions[name]));
    switch (filter) {
      case "empty": return value("bytes_sent") === 0 && value("bytes_received") === 0;
      case "no-reply": return value("bytes_received") === 0;
      case "reply": return value("bytes_received") > 0;
      case "instant": return value("duration_seconds") === 0;
      case "lasting": return value("duration_seconds") > 0;
      default: return true;
    }
  });
}

// Keep zeros separate. All other bins include the lower bound and exclude the upper.
const BYTE_BINS = ["0", "1–99", "100–999", "1,000–9,999", "10,000+"];
const TIME_BINS = ["0", "Over 0 to <1", "1 to <10", "10 to <60", "60+"];

export function trafficDistributions(file, result) {
  const positions = file ? null : inputPositions(describeColumns(result));
  return TRAFFIC_COLUMNS.map((name) => {
    const seconds = name === "duration_seconds";
    const bins = (seconds ? TIME_BINS : BYTE_BINS).map((label) => ({ label, Normal: 0, Suspicious: 0 }));
    const [small, medium, large] = seconds ? [1, 10, 60] : [100, 1000, 10000];
    result.predictions.forEach((prediction, index) => {
      const value = Number(file ? file.records[index].values[name]
        : inputText(result.rows[index], positions[name]));
      const bin = value === 0 ? 0 : value < small ? 1 : value < medium ? 2 : value < large ? 3 : 4;
      bins[bin][prediction] += 1;
    });
    return { name, bins };
  });
}

// An uploaded file can have the same name as an example but different contents.
// Check every field and row in order before using any saved comparison.
export function sameRecords(file, result) {
  if (file.total !== result.rows.length || !file.total) return false;
  const names = Object.keys(file.records[0].values);
  if (names.length !== result.header.length || names.some((name, i) => name !== result.header[i])) return false;
  return result.rows.every((row, i) =>
    row.length === names.length && names.every((name, j) => file.records[i].values[name] === row[j]));
}

// A pending replacement may leave the previous result in memory. It is never a source.
export function trafficSource(overview, analyze, choice) {
  const available = Boolean(analyze.current && analyze.result && !analyze.running && !analyze.error);
  const useAnalysis = available && choice !== "overview";
  const file = useAnalysis ? null : overview.file;
  const result = useAnalysis ? analyze.result : overview.result;
  return {
    available, useAnalysis, file, result,
    model: useAnalysis ? result.model : overview.model,
    fileName: useAnalysis ? result.fileName : file.fileName,
  };
}
