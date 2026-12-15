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
