// predict_csv.py's messages say exactly what is wrong. This adds one plain-English sentence
// on where to look and how to fix it. The original message is always shown as well.
import { ANALYSIS_MODELS, isUpgraded } from "./mlCatalog.js";

// Only suggest a smaller model if every required header is present exactly once.
// Python will still validate the records when the user chooses to run it.
export function smallerModel(model, columns) {
  if (!Array.isArray(columns)) return null;
  const counts = new Map();
  for (const name of columns) {
    if (name.toLowerCase() === "prediction") return null;
    counts.set(name, (counts.get(name) ?? 0) + 1);
  }
  let match = null;
  for (const candidate of ANALYSIS_MODELS) {
    if (candidate.inputs.length >= model.inputs.length || candidate.inputs.length <= (match?.inputs.length ?? 0)) continue;
    if (isUpgraded(candidate.id) && (counts.has("") || counts.size !== columns.length)) continue;
    if (candidate.inputs.every((name) => counts.get(name) === 1)) match = candidate;
  }
  return match;
}

// columns: the file's header names as the server read them (null if unknown).
export default function explainError(message, model, columns = null) {
  let m = message.match(/^required column '(.+?)' is missing/);
  if (m) {
    const missing = Array.isArray(columns) ? model.inputs.filter((name) => !columns.includes(name)) : [m[1]];
    return missing.length > 1
      ? `This file is missing ${missing.length} of the ${model.inputs.length} required columns. Use the template to check their names and supply actual measurements for each record.`
      : `Include ${m[1]} in the first line and supply its measured value for every record.`;
  }
  m = message.match(/^data row (\d+), column '(.+?)'/);
  if (m) {
    return `Open the file and find data row ${m[1]} (the ${ordinal(Number(m[1]))} record after the column names), then fix the value in the column ${m[2]}.`;
  }
  if (/not valid UTF-8/.test(message)) return "In Excel, use File, Save As, and choose “CSV UTF-8”.";
  if (/fields, but the header has/.test(message)) {
    return "That record has a different number of values than the header. A value that contains a comma needs quotes around it.";
  }
  if (/already has a 'prediction' column/.test(message)) {
    return "This looks like a file that was already labelled. Upload the original file instead.";
  }
  if (/appears \d+ times/.test(message)) return "Remove or rename the repeated column.";
  if (/has an empty name/.test(message)) return "Give every column a distinct name, including any extra columns.";
  if (/empty \(no header row\)|header but no data rows/.test(message)) return "The file has no records to label.";
  if (/not valid CSV/.test(message)) return "Look for a stray quote mark near that line.";
  if (/larger than 20 MB|more than [\d,]+ lines/.test(message)) return "Split the file into smaller files and analyze each one.";
  if (/busy/.test(message)) return "Wait a moment, then choose the file again.";
  return null;
}

function ordinal(n) {
  const tens = n % 100;
  if (tens >= 11 && tens <= 13) return `${n}th`;
  return `${n}${{ 1: "st", 2: "nd", 3: "rd" }[n % 10] ?? "th"}`;
}

export function sentence(message) {
  return message ? message.charAt(0).toUpperCase() + message.slice(1) : message;
}
