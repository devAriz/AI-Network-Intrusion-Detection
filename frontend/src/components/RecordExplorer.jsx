import { ChevronLeft, ChevronRight } from "lucide-react";
import { COLUMN_LABELS, formatCell, formatCount, NUMERIC_COLUMNS } from "../overview.js";
import { ShapeIcon } from "./Breakdown.jsx";

export const PAGE_SIZE = 10;

// The table of records. Its rows and the marks in the field select each other.
export default function RecordExplorer({
  file, result, model, visibleRows, selectedRow, onSelect, suspiciousOnly, onFilter, page, onPage,
}) {
  const pages = Math.max(1, Math.ceil(visibleRows.length / PAGE_SIZE));
  const first = page * PAGE_SIZE;
  const shown = visibleRows.slice(first, first + PAGE_SIZE);
  const total = formatCount(file.total);

  let countLine;
  if (!result.ok) countLine = `${total} records. No predictions: this model can't read this file.`;
  else if (suspiciousOnly) countLine = `Showing ${formatCount(visibleRows.length)} Suspicious of ${total} records`;
  else countLine = `Showing all ${total} records`;

  return (
    <section className="explorer" aria-labelledby="explorer-title">
      <div className="explorer-head">
        <div className="explorer-heading">
          <h2 id="explorer-title" className="section-title">Records</h2>
          <p className="explorer-count" aria-live="polite">{countLine}</p>
        </div>
        {result.ok && (
          <div className="explorer-actions">
            <button
              type="button"
              className={suspiciousOnly ? "toggle is-on" : "toggle"}
              aria-pressed={suspiciousOnly}
              onClick={() => onFilter(!suspiciousOnly)}
            >
              <ShapeIcon label="Suspicious" />
              Show suspicious only
            </button>
            {suspiciousOnly && (
              <button type="button" className="button button-quiet" onClick={() => onFilter(false)}>
                Show all {total} records
              </button>
            )}
          </div>
        )}
      </div>

      {shown.length === 0 ? (
        <p className="empty-line">
          None of the {total} records were flagged Suspicious by this model.
        </p>
      ) : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label={`Records in ${file.fileName}`}>
          <table className="table">
            <caption className="visually-hidden">
              Records in {file.fileName}. Select a row to inspect it and highlight its mark.
            </caption>
            <thead>
              <tr>
                <th scope="col" className="num">Row</th>
                {file.hasIds && <th scope="col">ID</th>}
                <th scope="col">Prediction</th>
                {file.columns.map((column) => {
                  const used = model.inputs.includes(column);
                  return (
                    <th
                      key={column}
                      scope="col"
                      className={[NUMERIC_COLUMNS.has(column) ? "num" : "", used ? "" : "is-unused"].join(" ").trim() || undefined}
                      title={used ? `CSV column: ${column}` : `CSV column: ${column} (not read by this model)`}
                    >
                      {COLUMN_LABELS[column]}
                    </th>
                  );
                })}
                {file.hasNotes && <th scope="col">Note</th>}
              </tr>
            </thead>
            <tbody>
              {shown.map((row) => {
                const record = file.records[row - 1];
                const prediction = result.ok ? result.predictions[row - 1] : null;
                const selected = row === selectedRow;
                return (
                  <tr
                    key={row}
                    className={selected ? "is-selected" : undefined}
                    onClick={() => onSelect(row)}
                  >
                    <td className="num">
                      <button
                        type="button"
                        className="row-button"
                        aria-pressed={selected}
                        aria-label={`Inspect row ${row}`}
                        onClick={(event) => {
                          event.stopPropagation();
                          onSelect(row);
                        }}
                      >
                        {row}
                      </button>
                    </td>
                    {file.hasIds && <td>{record.id}</td>}
                    <td>
                      {prediction ? (
                        <span className={`prediction is-${prediction.toLowerCase()}`}>
                          <ShapeIcon label={prediction} />
                          {prediction}
                        </span>
                      ) : (
                        <span className="no-prediction">Not available</span>
                      )}
                    </td>
                    {file.columns.map((column) => (
                      <td
                        key={column}
                        className={[NUMERIC_COLUMNS.has(column) ? "num" : "", model.inputs.includes(column) ? "" : "is-unused"].join(" ").trim() || undefined}
                      >
                        {formatCell(record.values[column])}
                      </td>
                    ))}
                    {file.hasNotes && <td className="note-cell">{record.note}</td>}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {pages > 1 && (
        <div className="pager">
          <span>
            Rows {formatCount(first + 1)}–{formatCount(first + shown.length)} of{" "}
            {formatCount(visibleRows.length)}
          </span>
          <button type="button" className="icon-button" onClick={() => onPage(page - 1)}
            disabled={page === 0} aria-label="Previous page">
            <ChevronLeft size={18} aria-hidden="true" />
          </button>
          <button type="button" className="icon-button" onClick={() => onPage(page + 1)}
            disabled={page >= pages - 1} aria-label="Next page">
            <ChevronRight size={18} aria-hidden="true" />
          </button>
        </div>
      )}
      {result.ok && file.columns.some((c) => !model.inputs.includes(c)) && (
        <p className="table-key">Dimmed columns are in the file but not read by this model.</p>
      )}
    </section>
  );
}
