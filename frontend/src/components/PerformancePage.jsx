import { useRef, useState } from "react";
import { ArrowRight, ChevronDown, Download } from "lucide-react";
import { ATTACK_STATS, BENCHMARK, HELDOUT_SET, MODELS, formatCount as count, shortModelName } from "../overview.js";
import { ANALYSIS_MODELS, ML_RESULTS } from "../mlCatalog.js";
import saveTextFile from "../download.js";
import { importanceRows } from "../importance.js";

const percentage = (n) => (100 * n).toFixed(1) + "%";
const score = (n) => n.toFixed(3);
const baseline = {
  id: "baseline", name: "Training majority", heldout: BENCHMARK.baseline,
  validation_f1: BENCHMARK.baseline_validation_f1,
};
const rows = [...MODELS, baseline];
const metrics = { recall: "Recall", precision: "Precision", f1: "F1", accuracy: "Accuracy" };
const shortName = (m) => m.id === "baseline" ? "Majority baseline" : shortModelName(m);

const rate = (n) => (100 * n).toFixed(2) + "%";
const cohorts = { independent: "KDDTest+ · clean test", comparison: "KDDTrain+ · retrospective" };
const modelName = (m) => m.schema === "compact" ? "Compact · 16 inputs"
  : m.schema === "full" ? "Expanded · 40 inputs" : shortName(m);

function downloadEvaluation() {
  const fields = ["recall", "accuracy", "fp", "fpr", "precision", "f1", "tp", "fn", "tn"];
  const lines = [["dataset", "model", "rows", "attacks", "normal", ...fields]];
  for (const key of Object.keys(cohorts)) {
    const { dataset, rows, attacks, normal, metrics } = ML_RESULTS[key];
    for (const [id, point] of Object.entries(metrics)) {
      lines.push([dataset, id, rows, attacks, normal, ...fields.map((field) => point[field])]);
    }
  }
  saveTextFile(lines.map((line) => line.join(",")).join("\r\n") + "\r\n", "nsl_kdd_evaluation.csv");
}

function FinalResults() {
  const [key, setKey] = useState("independent");
  const cohort = ML_RESULTS[key];
  const clean = key === "independent";
  const { normal, attacks, metrics } = cohort;
  return (
    <section className="panel comparison final-results" aria-labelledby="evaluation-title">
      <div className="compare-head">
        <h3 className="section-title" id="evaluation-title">Frozen model results</h3>
        <div className="metric-choices" role="group" aria-label="Evaluation dataset">
          {Object.entries(cohorts).map(([id, label]) => (
            <button type="button" key={id} aria-pressed={key === id} onClick={() => setKey(id)}>{label}</button>
          ))}
        </div>
      </div>
      <div aria-live="polite" aria-atomic="true">
        <p><b>{count(cohort.rows)} records</b> · {count(attacks)} attacks · {count(normal)} normal</p>
        <p>{clean
          ? "KDDTest+ is the only clean test. The plan fixed before scoring included the compact model and the four original models."
          : "This comparison is retrospective. We studied earlier errors on these rows before choosing the compact inputs."}</p>
      </div>
      <p className="scroll-hint">Swipe or scroll sideways to see false alarms and all other metrics.</p>
      <div className="table-wrap" tabIndex={0} role="region" aria-label="Final model scores">
        <table className="table">
          <caption className="visually-hidden">{cohorts[key]}. False alarm rates use all normal records.</caption>
          <thead><tr>
            <th scope="col">Model</th><th scope="col">Recall</th><th scope="col">Accuracy</th>
            <th scope="col">False alarms (rate)</th><th scope="col">Precision</th><th scope="col">F1</th>
            <th scope="col">Caught</th><th scope="col">Missed</th>
          </tr></thead>
          <tbody>{ANALYSIS_MODELS.map((model) => {
            const m = metrics[model.id];
            return (
              <tr key={model.id} data-model={model.id}>
                <th scope="row">
                  {modelName(model)}
                  {model.recommended && <span className="compare-tag">Recommended</span>}
                </th>
                {m ? <>
                  <td>{rate(m.recall)}</td><td>{rate(m.accuracy)}</td>
                  <td>{count(m.fp)} ({rate(m.fpr)})</td>
                  <td>{rate(m.precision)}</td><td>{rate(m.f1)}</td>
                  <td>{count(m.tp)}</td><td>{count(m.fn)}</td>
                </> : <td colSpan={7} className="unscored"><span>Not evaluated on KDDTest+</span></td>}
              </tr>
            );
          })}</tbody>
        </table>
      </div>
      <p>False alarms are normal records flagged as suspicious. Always predicting Normal would give{" "}
        {rate(normal / cohort.rows)} accuracy and zero recall.</p>
    </section>
  );
}

function downloadScores() {
  const fields = [...Object.keys(metrics), "true_negatives", "false_positives", "false_negatives", "true_positives"];
  const csv = [["model", "mean_validation_f1", ...fields.map((f) => "heldout_" + f)],
    ...rows.map((m) => [m.id, m.validation_f1, ...fields.map((f) => m.heldout[f])])];
  saveTextFile(csv.map((line) => line.join(",")).join("\r\n") + "\r\n", "nsl_kdd_model_comparison.csv");
}

function Matrix({ model }) {
  const r = model.heldout;
  return (
    <section className="panel matrix" aria-labelledby="matrix-title">
      <h3 className="section-title" id="matrix-title">Confusion matrix · KDDTrain+ retrospective</h3>
      <p>Rows show the true label. Columns show the prediction.</p>
      <table>
        <caption className="visually-hidden">KDDTrain+ retrospective outcomes for {shortName(model)}</caption>
        <thead><tr><th scope="col">True label</th><th scope="col">Predicted Normal</th><th scope="col">Predicted Suspicious</th></tr></thead>
        <tbody>
          <tr><th scope="row">Really Normal</th>
            <td><strong>{count(r.true_negatives)}</strong>Correct normal</td>
            <td className="mistake"><strong>{count(r.false_positives)}</strong>False alarms</td>
          </tr>
          <tr><th scope="row">Really an attack</th>
            <td className="mistake"><strong>{count(r.false_negatives)}</strong>Missed attacks</td>
            <td><strong>{count(r.true_positives)}</strong>Caught attacks</td>
          </tr>
        </tbody>
      </table>
    </section>
  );
}

function Explain({ model }) {
  const r = model.heldout;
  const missed = ATTACK_STATS.types.map(t => ({ name: t.attack_type, n: t.total - t.caught[model.id] }))
    .sort((a, b) => b.n - a.n);
  const details = BENCHMARK.details[model.id];
  const alarms = details?.false_alarms_by_service[0];
  return (
    <section className="panel readout">
      <h3 className="section-title">What the scores mean</h3>
      <p><b>Accuracy</b> counts every correct prediction. Normal records make up {percentage(HELDOUT_SET.normal / HELDOUT_SET.records)} of the KDDTrain+ retrospective sample, so high accuracy can hide many missed attacks.</p>
      <p><b>Recall</b> measures attacks caught. This model caught {count(r.true_positives)} of {count(HELDOUT_SET.attacks)} ({percentage(r.recall)}).</p>
      <p><b>Precision</b> measures how often a flag was correct. Of {count(r.true_positives + r.false_positives)} flags, {count(r.false_positives)} were false alarms.</p>
      <p><b>F1</b> combines precision and recall. A low value for either pulls F1 down.</p>
      {details ? <p className="detail-note">Most misses by type came from <b>{missed[0].name}</b> ({count(missed[0].n)}).
        {alarms && <> The service with the most false alarms was <b>{alarms.service}</b> ({count(alarms.false_alarms)}).</>}</p>
        : <p className="detail-note">The baseline always predicts {r.settings.predict}, the most common label in training. It flags every normal connection too.</p>}
    </section>
  );
}

// What the inspected model relied on during training (feature importance, saved by
// train_compare.py). Global for the model; never the reason for one flag.
function Importance({ model }) {
  if (model.id === "baseline") {
    return (
      <section className="panel readout importance-panel" aria-labelledby="importance-title">
        <h3 className="section-title" id="importance-title">What the model relied on</h3>
        <p>The baseline reads no inputs at all. It gives every record the label that was most common in training ({model.heldout.settings.predict}), so it catches every attack and also flags every normal record.</p>
      </section>
    );
  }
  const { rows, rest } = importanceRows(BENCHMARK.details[model.id].top_inputs);
  const nine = model.inputs.length === 9;
  return (
    <section className="panel readout importance-panel" aria-labelledby="importance-title">
      <h3 className="section-title" id="importance-title">What the model relied on</h3>
      <p>Feature importance: the share of the model&apos;s splitting work done by each input during training. All shares add up to 100%.{nine && " The 9-input models split each text column into yes/no columns, such as Service = http."}</p>
      <table className="importance-table">
        <caption className="visually-hidden">Feature importance for {shortName(model)}</caption>
        <thead><tr><th scope="col">Input</th><th scope="col" className="num">Share</th><th scope="col"><span className="visually-hidden">Bar</span></th></tr></thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.input}>
              <th scope="row" title={r.input}>{r.label}</th>
              <td className="num">{percentage(r.share)}</td>
              <td aria-hidden="true"><div className="importance-track"><span style={{ width: percentage(r.share) }} /></div></td>
            </tr>
          ))}
          {rest > 0.0005 && (
            <tr className="is-rest">
              <th scope="row">All other inputs</th>
              <td className="num">about {percentage(rest)}</td>
              <td aria-hidden="true"><div className="importance-track"><span style={{ width: percentage(rest) }} /></div></td>
            </tr>
          )}
        </tbody>
      </table>
      <p className="detail-note">This describes the model as a whole. It doesn&apos;t explain why one record was flagged, and a large share doesn&apos;t mean an input causes attacks.</p>
    </section>
  );
}

export default function PerformancePage({ selected, onSelect }) {
  const [metric, setMetric] = useState("recall");
  const tableRef = useRef(null);
  // On a narrow screen the chosen column can be off to the right. Scroll it into view
  // beside the model names, which stay fixed on the left, so the button visibly does something.
  const showMetric = (key) => {
    setMetric(key);
    const wrap = tableRef.current;
    const cell = wrap?.querySelector(`th[data-metric="${key}"]`);
    const names = wrap?.querySelector("thead th");
    if (!cell || !names) return;
    const left = cell.offsetLeft - names.offsetWidth;
    const right = cell.offsetLeft + cell.offsetWidth - wrap.clientWidth;
    if (wrap.scrollLeft > left) wrap.scrollLeft = left;
    else if (wrap.scrollLeft < right) wrap.scrollLeft = right;
  };
  const model = rows.find(m => m.id === selected);
  const winner = MODELS.find(m => m.chosen_by_validation);
  const train = BENCHMARK.training;
  return (
    <div className="performance">
      <header className="intro">
        <div><h2 className="page-title">Model Performance</h2>
          <p className="lede">No evaluated model reached both 90% recall and 90% accuracy.</p>
        </div>
        <button type="button" className="button button-outline" onClick={downloadEvaluation}><Download size={17} aria-hidden="true" /> Export both datasets</button>
      </header>
      <FinalResults />
      <section className="panel comparison">
        <div className="compare-head">
          <h3 className="section-title">Original models · KDDTrain+ retrospective</h3>
          <div className="metric-choices" role="group" aria-label="Metric to highlight">
            {Object.entries(metrics).map(([key, label]) => <button type="button" key={key} aria-pressed={metric === key}
              onClick={() => showMetric(key)}>{label}</button>)}
          </div>
        </div>
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Comparison table · KDDTrain+ retrospective" ref={tableRef}>
          <table className="table">
            <caption className="visually-hidden">Select an original model or the baseline to inspect its KDDTrain+ retrospective results. Only validation F1 comes from training.</caption>
            <thead><tr><th scope="col">Model</th>
              {Object.entries(metrics).map(([key, label]) => <th scope="col" key={key} data-metric={key}>{label}</th>)}
              <th scope="col">False alarms</th><th scope="col">Missed</th>
              <th scope="col" className="validation-f1">Validation F1</th></tr></thead>
            <tbody>{rows.map(m => (
              <tr key={m.id} className={selected === m.id ? "is-selected" : ""} onClick={() => onSelect(m.id)}>
                <th scope="row"><button type="button" aria-pressed={selected === m.id} onClick={() => onSelect(m.id)}>
                  {shortName(m)}</button></th>
                {Object.keys(metrics).map(key => <td key={key} className={key === metric ? "comp-highlight" : ""}>
                  {key === "f1" ? score(m.heldout[key]) : percentage(m.heldout[key])}
                  {key === metric && <span style={{width: percentage(m.heldout[key])}} />}
                </td>)}
                <td>{count(m.heldout.false_positives)}</td><td>{count(m.heldout.false_negatives)}</td>
                <td className="validation-f1">{score(m.validation_f1)}</td>
              </tr>
            ))}</tbody>
          </table>
        </div>
        <p>Inspect the original four models and their training-majority baseline on {count(HELDOUT_SET.records)} KDDTrain+ rows.
          {" "}<strong>{shortName(winner)}</strong> had the highest mean validation F1 ({score(winner.validation_f1)})
          among the originals. Its retrospective F1 was {score(winner.heldout.f1)}.</p>
        <button type="button" className="button button-outline original-export" onClick={downloadScores}><Download size={17} aria-hidden="true" /> Export scores</button>
      </section>
      <div className="compare-head detail-select">
        <label htmlFor="inspect-model">Inspect KDDTrain+ retrospective results</label>
        <div className="select-wrap">
          <select id="inspect-model" value={selected} onChange={e => onSelect(e.target.value)}>
            {rows.map(m => <option key={m.id} value={m.id}>{shortName(m)}</option>)}
          </select><ChevronDown size={18} aria-hidden="true" />
        </div>
      </div>
      <div className="duo" aria-live="polite"><Matrix model={model} /><Explain model={model} /></div>
      <Importance model={model} />
      <section className="panel split-note">
        <h3 className="section-title">Why the results differ</h3>
        <p>Records with the same duration and byte counts stayed together. This prevents identical three-value inputs appearing on both sides. Large groups also made the label balance uneven.</p>
        {[["Training", train.Suspicious, train.total], ["Retrospective", HELDOUT_SET.attacks, HELDOUT_SET.records]].map(([label, n, total]) =>
          <div className="split-line" key={label}><b>{label}</b>
            <div className="distribution" aria-hidden="true"><span style={{ width: percentage(n / total) }} /></div>
            <span>{count(n)} of {count(total)} Suspicious ({percentage(n / total)})</span>
          </div>)}
        <p>We validated the four original models on five parts of the training set. The largest had {count(Math.max(...BENCHMARK.fold_sizes))} records and the smallest had {count(Math.min(...BENCHMARK.fold_sizes))}. Each contributed one fifth of the selection score. Four attack types were absent from the KDDTrain+ retrospective sample.</p>
        <a href="#/attacks">Explore attack types <ArrowRight size={16} aria-hidden="true" /></a>
      </section>
    </div>
  );
}
