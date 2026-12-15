// Hand the visitor a text file to save. It is made in this browser tab from text the local
// server already sent, so nothing is uploaded or fetched again.
export default function saveTextFile(text, fileName) {
  const blob = new Blob([text], { type: "text/csv;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = fileName;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

// "connections.csv" -> "connections"
export const baseName = (fileName) => fileName.replace(/\.csv$/i, "");

// Match the Python CSV writer for a subset of records, including quoted notes
// containing commas or newlines. Never split a CSV into lines to filter it.
export function filteredCsv(result, rowNumbers) {
  function escapeCell(value) {
    return /[",\r\n]/.test(value) ? '"' + value.replaceAll('"', '""') + '"' : value;
  }
  const lines = [[...result.header, "prediction"].map(escapeCell).join(",")];
  for (const row of rowNumbers) {
    const cells = [...result.rows[row - 1], result.predictions[row - 1]];
    lines.push(cells.map(escapeCell).join(","));
  }
  return lines.join("\r\n") + "\r\n";
}

// A CSV to start from: an ID column, the model's required columns in its order, and one
// example row (the first record of the classroom demo that fits this model), so the file
// can be analyzed as it is and then filled with real records.
export function templateCsv(model, example) {
  const columns = ["connection_id", ...model.inputs];
  const values = [example.id ?? "example-1", ...model.inputs.map((name) => String(example.values[name]).trim())];
  return columns.join(",") + "\r\n" + values.join(",") + "\r\n";
}

export const templateName = (model) => `nids_template_${model.inputs.length}_columns.csv`;

// The first lines of a CSV, to preview a download (lines inside quotes are kept together).
export function firstLines(csv, count) {
  const lines = [];
  let start = 0;
  let quoted = false;
  for (let i = 0; i < csv.length && lines.length < count; i += 1) {
    if (csv[i] === '"') quoted = !quoted;
    else if (csv[i] === "\n" && !quoted) {
      lines.push(csv.slice(start, i).replace(/\r$/, ""));
      start = i + 1;
    }
  }
  if (lines.length < count && start < csv.length) lines.push(csv.slice(start).replace(/\r?\n$/, ""));
  return lines;
}
