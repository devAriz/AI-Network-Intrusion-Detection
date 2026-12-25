import { useMemo } from "react";
import { ArrowRight, Scale } from "lucide-react";
import { COLUMN_LABELS, formatCount, getDatasetInfo, MODELS } from "../overview.js";
import { agreement, comparisonModels, disagreements, modelResults, trafficDistributions } from "../stats.js";
import { plural, rowList } from "../alerts.js";
import { ShapeIcon } from "./Breakdown.jsx";
import "../stats.css";
import CountUp from "./CountUp.jsx";

// One measurement's ranges as a small table. Each bar's length is the number of records in
// that range (compared with the largest range); its amber part is the share the model flagged.
function Distribution({ column, bins, largest, total }) {
  const name = COLUMN_LABELS[column];
  return (
    <figure className="dist">
      <figcaption className="dist-title">{name}</figcaption>
      <table className="dist-table">
        <caption className="visually-hidden">
          {name}: records in each range and how many of them were flagged Suspicious.
        </caption>
        <thead className="visually-hidden">
          <tr><th scope="col">Range</th><th scope="col">Records and flags</th><th scope="col">Records</th><th scope="col">Flagged</th></tr>
        </thead>
        <tbody>
          {bins.map((bin) => (
            <tr key={bin.label} className={bin.total === 0 ? "is-empty" : undefined}>
              <th scope="row">{bin.label}</th>
              <td className="dist-bar-cell" aria-hidden="true">
                <span className="dist-track">
                  <span className="dist-bar" style={{ width: `${largest ? (100 * bin.total) / largest : 0}%` }}>
                    {bin.Suspicious > 0 && <span className="dist-flagged" style={{ width: `${(100 * bin.Suspicious) / bin.total}%` }} />}
                  </span>
                </span>
              </td>
              <td className="num">{formatCount(bin.total)}</td>
              <td className="num dist-flags">{bin.total ? `${formatCount(bin.Suspicious)} flagged` : "–"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="visually-hidden">All {formatCount(total)} records are counted once.</p>
    </figure>
  );
}

// Models on the same records: how many each flags and how often it agrees with the
// model that labelled this source.
function ModelComparison({ source, comparison }) {
  const fromPython = source.id === "analysis";
  const results = modelResults(source, fromPython ? comparison.answers : {});
  const base = results[source.model.id];
  const total = source.predictions.length;
  const models = comparisonModels(source);
  const upgraded = models.length > MODELS.length;
  const count = upgraded ? "six" : "four";
  const known = models.filter((m) => results[m.id]);
  const complete = known.length === models.length;
  const split = complete ? disagreements(results) : [];
  const readable = known.filter((m) => results[m.id].ok).length;
  const serverDown = fromPython && Object.values(comparison.answers).some((a) => a.serverDown);

  return (
    <section className="model-compare" aria-labelledby="model-compare-title">
      <h4 id="model-compare-title" className="subsection-title"><Scale size={18} aria-hidden="true" />
        {upgraded ? "Original and upgraded models on this file" : "All four original models on this file"}
      </h4>
      {fromPython && !comparison.asked ? (
        <div className="compare-ask">
          <p>
            Python will check the other {upgraded ? "five" : "three"} models on the same {plural(total, "record", "records", formatCount)}.
            {" "}If any columns are missing, you’ll see which models need them.
            {upgraded && " The 16-column and 9-column models use different measurements."}
            {" "}The file stays on this computer.
          </p>
          <button type="button" className="button button-outline" onClick={comparison.compare}>
            Compare all {count} models on this file
          </button>
        </div>
      ) : (
        <>
          <div className="table-wrap" tabIndex={0} role="region" aria-label="Models compared on this file">
            <table className="table compare-table">
              <caption className="visually-hidden">
                How many records of {source.fileName} each model flags, and how many it labels the
                same way as {source.model.name}.
              </caption>
              <thead>
                <tr>
                  <th scope="col">Model</th>
                  <th scope="col" className="num">Suspicious</th>
                  <th scope="col" className="num">Normal</th>
                  <th scope="col" className="num">Agrees with selected model</th>
                </tr>
              </thead>
              <tbody aria-live="polite">
                {models.map((m) => {
                  const r = results[m.id];
                  const isBase = m.id === source.model.id;
                  return (
                    <tr key={m.id} className={isBase ? "is-selected" : undefined}>
                      <th scope="row">
                        {m.name}
                        {isBase && <span className="compare-tag">labelled this view</span>}
                      </th>
                      {!r ? (
                        <td colSpan={3} className="compare-wait">{comparison.running ? "Waiting for the local server…" : "Not run"}</td>
                      ) : !r.ok ? (
                        <td colSpan={3} className="compare-cant">Can&apos;t read this file: {r.error}</td>
                      ) : (
                        <>
                          <td className="num"><ShapeIcon label="Suspicious" /> {formatCount(r.counts.Suspicious)}</td>
                          <td className="num"><ShapeIcon label="Normal" /> {formatCount(r.counts.Normal)}</td>
                          <td className="num">
                            {isBase ? "–" : `${formatCount(agreement(base.predictions, r.predictions))} of ${formatCount(total)}`}
                          </td>
                        </>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {serverDown && (
            <p className="compare-cant" role="alert">
              The local server stopped answering. Start it again, then{" "}
              <button type="button" className="text-button" onClick={comparison.compare}>retry the comparison</button>.
            </p>
          )}
          {complete && readable >= 2 && (
            <p className="compare-summary" role="status">
              {split.length === 0
                ? `The ${readable} models that can read this file agree on every record.`
                : `The ${readable} models that can read this file disagree on ${plural(split.length, "record", "records", formatCount)}: ${rowList(split)}.`}
            </p>
          )}
        </>
      )}
    </section>
  );
}

/**
 * Predictions in the data on screen now: the current Analyze CSV results, or the Overview's
 * example file. Binary labels only. Attack types are never assigned to these records.
 */
export default function TrafficStats({ sources, source, onSource, comparison }) {
  const distributions = useMemo(() => (source ? trafficDistributions(source) : []), [source]);
  if (!source) {
    return (
      <section className="results traffic" aria-labelledby="traffic-title">
        <h3 id="traffic-title" className="section-title">Predictions in your data</h3>
        <p className="empty-line">
          There is nothing to describe yet. <a href="#/analyze">Analyze a CSV</a>, or choose a model on
          the <a href="#/overview">Overview</a> that can read its example file.
        </p>
      </section>
    );
  }
  const total = source.predictions.length;
  const hasAnalysis = sources.some((s) => s.id === "analysis");
  const hasOverview = sources.some((s) => s.id === "overview");
  const overviewName = hasOverview ? getDatasetInfo(sources.find((s) => s.id === "overview").datasetId).name : null;

  return (
    <section className="results traffic" aria-labelledby="traffic-title">
      <div className="results-head">
        <div>
          <h3 id="traffic-title" className="section-title">Predictions in your data</h3>
          <p className="results-source">
            Labelled by <strong>{source.model.name}</strong> from <strong>{source.fileName}</strong>
            {source.id === "analysis" ? " (your current analysis)." : ` (the Overview's ${overviewName}).`}
          </p>
        </div>
        {sources.length > 1 && (
          <div className="segmented" role="group" aria-label="Which data to describe">
            <button type="button" aria-pressed={source.id === "analysis"} onClick={() => onSource("analysis")}>
              Current analysis
            </button>
            <button type="button" aria-pressed={source.id === "overview"} onClick={() => onSource("overview")}>
              Overview example
            </button>
          </div>
        )}
      </div>
      {!hasAnalysis && (
        <p className="table-key traffic-hint">
          To describe your own file, <a href="#/analyze">analyze a CSV</a>. Until then this shows the
          Overview&apos;s example.
        </p>
      )}

      <dl className="result-counts">
        <div>
          <dt>Records</dt>
          <dd className="count-value"><CountUp value={total} /></dd>
          <dd className="count-share">rows in {source.fileName}</dd>
        </div>
        <div className="is-suspicious">
          <dt><ShapeIcon label="Suspicious" />Suspicious</dt>
          <dd className="count-value"><CountUp value={source.counts.Suspicious} /> <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">{source.shares.Suspicious} flagged for review</dd>
        </div>
        <div className="is-normal">
          <dt><ShapeIcon label="Normal" />Normal</dt>
          <dd className="count-value"><CountUp value={source.counts.Normal} /> <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">{source.shares.Normal} not flagged</dd>
        </div>
      </dl>

      <h4 className="subsection-title">Where the flags fall</h4>
      <p className="dist-intro">
        Each record is counted once in each chart, by its duration, bytes sent and bytes received.
        A bar&apos;s length is the number of records in that range; its{" "}
        <span className="key-flagged">amber part</span> is the share the model flagged.
      </p>
      <div className="dist-grid">
        {distributions.map((d) => <Distribution key={d.column} {...d} total={total} />)}
      </div>

      <ModelComparison source={source} comparison={comparison} />

      <p className="table-key">
        The models only answer Normal or Suspicious, so these numbers never name an attack. A flag
        means &ldquo;look at this record&rdquo;, not a confirmed attack. The attack types further down
        come from labelled test data, not from this file.{" "}
        {source.id === "analysis" && <a href="#/alerts">Review the {formatCount(source.counts.Suspicious)} flagged records <ArrowRight size={14} aria-hidden="true" /></a>}
      </p>
    </section>
  );
}
