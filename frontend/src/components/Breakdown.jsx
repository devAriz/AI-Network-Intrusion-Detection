import { formatCount } from "../overview.js";
import CountUp from "./CountUp.jsx";

export function ShapeIcon({ label }) {
  return <span className={`shape-icon is-${label.toLowerCase()}`} aria-hidden="true" />;
}

// Says which records a model switch changed; shown under the field, next to their pulses.
export function ChangeNote({ change, total }) {
  if (!change) return null;
  const n = change.rows.length;
  const describe = (c) => `row ${c.row}${c.id ? ` (${c.id})` : ""} is now ${c.to}`;
  const lead = `Switching to ${change.toName} changed`;
  if (n === 0) {
    return (
      <p className="change-note" role="status">
        {lead} none of the {formatCount(total)} predictions.
      </p>
    );
  }
  if (n <= 4) {
    return (
      <p className="change-note" role="status">
        {lead} {n} of {formatCount(total)} predictions: {change.rows.map(describe).join("; ")}.
      </p>
    );
  }
  // Many changes: a count that stays, and the rows on request (the pulses fade quickly).
  return (
    <div className="change-note" role="status">
      <p>{lead} {n} of {formatCount(total)} predictions.</p>
      <details>
        <summary>List the {n} changed rows</summary>
        <ul>
          {change.rows.map((c) => (
            <li key={c.row}>{describe(c)}</li>
          ))}
        </ul>
      </details>
    </div>
  );
}

// The compact numerical summary. Its shapes double as the field's legend.
export default function Breakdown({ file, result }) {
  const { counts, shares } = result;
  const total = formatCount(file.total);
  // With three-digit counts a narrow phone can't fit "383 of 400 records" on one line, so
  // the stylesheet then puts "of 400 records" under the number in both columns alike.
  const longCounts = file.total >= 100;
  return (
    <section className={`breakdown${longCounts ? " has-long-counts" : ""}`} aria-labelledby="breakdown-title">
      <h2 id="breakdown-title" className="section-title">Prediction breakdown</h2>
      <div className="distribution" aria-hidden="true">
        <span style={{ width: `${100 * counts.Suspicious / file.total}%` }} />
      </div>
      <dl className="counts">
        <div className="count is-suspicious">
          <dt>
            <ShapeIcon label="Suspicious" />
            Suspicious
          </dt>
          <dd className="count-value">
            <CountUp value={counts.Suspicious} /> <span className="count-of">of {total} records</span>
          </dd>
          <dd className="count-share">{shares.Suspicious} of this file</dd>
        </div>
        <div className="count is-normal">
          <dt>
            <ShapeIcon label="Normal" />
            Normal
          </dt>
          <dd className="count-value">
            <CountUp value={counts.Normal} /> <span className="count-of">of {total} records</span>
          </dd>
          <dd className="count-share">{shares.Normal} of this file</dd>
        </div>
      </dl>
      <p className="flag-note">A flag means the record needs review.</p>
    </section>
  );
}
