// predict_csv.py's messages say exactly what is wrong. This adds one plain-English sentence
// on where to look and how to fix it. The original message is always shown as well.
const BASIC = ["duration_seconds", "bytes_sent", "bytes_received"];

// columns: the file's header names as the server read them (null if unknown).
export default function explainError(message, model, columns = null) {
  let m = message.match(/^required column '(.+?)' is missing/);
  if (m) {
    // Suggest a 3-feature model only if the header has each of the three columns those
    // models need exactly once (the same rule predict_csv.py applies).
    const once = (name) => Array.isArray(columns) && columns.filter((c) => c === name).length === 1;
    const threeWouldWork = model.inputs.length > 3 && BASIC.every(once);
    return threeWouldWork
      ? `This model reads ${model.inputs.length} columns and the file has no column named ${m[1]}. Add that column, or choose a 3-feature model: this file has the 3 columns those need.`
      : `Add a column named ${m[1]} to the first line of the file (the line with the column names).`;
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
