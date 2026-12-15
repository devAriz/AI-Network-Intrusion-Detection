import { COLUMN_LABELS, formatCell, formatCount } from "../overview.js";
import { ShapeIcon } from "./Breakdown.jsx";

function Values({ columns, record, muted }) {
  return (
    <dl className={muted ? "values is-muted" : "values"}>
      {columns.map((column) => (
        <div key={column} title={`CSV column: ${column}`}>
          <dt>{COLUMN_LABELS[column]}</dt>
          <dd>{formatCell(record.values[column])}</dd>
        </div>
      ))}
    </dl>
  );
}

// Everything known about the selected record: row, ID, prediction and its values.
export default function Inspector({ file, result, model, selectedRow, hiddenByFilter, onShowAll }) {
  const record = file.records[selectedRow - 1];
  if (!record) return null;
  const prediction = result.predictions[selectedRow - 1];
  const others = file.columns.filter((column) => !model.inputs.includes(column));

  return (
    <section className="inspector" aria-labelledby="inspector-title">
      <h2 id="inspector-title" className="section-title">Selected record</h2>
      <div aria-live="polite">
        <p className="inspector-head">
          <span className="inspector-row">Row {record.row}</span>
          <span className="inspector-of">of {formatCount(file.total)}</span>
          {record.id && <span className="inspector-id">{record.id}</span>}
        </p>
        <p className={`inspector-class is-${prediction.toLowerCase()}`}>
          <ShapeIcon label={prediction} />
          Predicted <strong>{prediction}</strong>
        </p>
      </div>
      <p className="values-heading">Read by this model</p>
      <Values columns={model.inputs} record={record} />
      {others.length > 0 && (
        <>
          <p className="values-heading">Also in the file, not read by this model</p>
          <Values columns={others} record={record} muted />
        </>
      )}
      {record.note && <p className="inspector-note">Note in the file: “{record.note}”</p>}
      {hiddenByFilter && (
        <p className="hidden-note">
          This record is Normal, so “Show suspicious only” hides it in the table.{" "}
          <button type="button" className="text-button" onClick={onShowAll}>
            Show all {formatCount(file.total)} records
          </button>
        </p>
      )}
    </section>
  );
}
