import { useState } from "react";
import { ArrowRight, ChevronDown, FileSpreadsheet, Lightbulb, Split, Target, Trees, ScanSearch } from "lucide-react";
import { BENCHMARK, COLUMN_HELP, DEFAULT_MODEL_ID, HELDOUT_SET, MODELS, formatCount, getModel, shortModelName } from "../overview.js";
import { importanceRows } from "../importance.js";
import { ML_RESULTS } from "../mlCatalog.js";
import ArchitectureDiagram from "./ArchitectureDiagram.jsx";
import "../about.css";

const percent = (part, whole) => `${((100 * part) / whole).toFixed(1)}%`;

const OBJECTIVES = [
  "Read connection records from CSV files and refuse bad input with a message that names the row and column.",
  "Prepare the public NSL-KDD dataset in a repeatable way, documenting every field and count.",
  "Train decision trees and random forests, and compare them fairly with a simple baseline on records they never saw.",
  "Label new files the same way from the command line and from this dashboard.",
  "Explain results, mistakes and limits in plain language.",
  "Keep everything on one computer: no network capture and no uploads to other services.",
];

// Ideas that were deliberately left out of this first-semester version.
const FUTURE = [
  ["Newer data", "Plan a new study on more recent network records with compatible fields."],
  ["Changes over time", "Check how performance changes when training and evaluation records come from different time periods."],
  ["Review workload", "Estimate how many alerts a reviewer would receive per day in a new setting."],
  ["Explaining one prediction", "Show the questions a decision tree asked about one record, as the reason for that single label."],
  ["Learning from reviews", "Let reviewers mark flagged records as confirmed or not, to build a labelled set from their own network, with permission."],
];

export default function AboutPage() {
  const [id, setId] = useState(DEFAULT_MODEL_ID);
  const model = getModel(id);
  const { settings, top_inputs: topInputs } = BENCHMARK.details[id];
  const { rows: inputs } = importanceRows(topInputs);
  const train = BENCHMARK.training;
  const total = train.total + HELDOUT_SET.records;
  const stages = [
    [FileSpreadsheet, "Prepare", "Each CSV row describes one recorded connection. We check the required fields and keep genuine zero values."],
    [Split, "Separate", "Connections with the same duration and byte counts stay together. We kept " + formatCount(HELDOUT_SET.records) + " rows for retrospective comparison."],
    [Trees, "Train", "We use " + formatCount(train.total) + " labeled examples. Grouped validation used five folds for the originals and four for the upgrades."],
    [ScanSearch, "Predict", "A saved model labels each new row Normal or Suspicious. A person should review each flag before drawing conclusions."],
  ];
  return (
    <article className="about-model">
      <header className="intro"><div>
        <h2 className="page-title">About the Model</h2>
        <p className="lede">The problem, how a recorded connection becomes a prediction, and where the data comes from.</p>
      </div><a className="button button-outline" href="#/performance">Compare models <ArrowRight size={17} aria-hidden="true" /></a></header>

      <div className="duo about-goals">
        <section className="panel readout" aria-labelledby="problem-title">
          <h3 className="section-title" id="problem-title"><Target size={20} aria-hidden="true" /> The problem</h3>
          <p>A network carries thousands of connections. Most are harmless, and nobody can inspect every one. An intrusion detection system (IDS) points people to the few that look like attacks, so they can check those first.</p>
          <p>This project asks a simple question: using only a few basic measurements of each connection, how well can a trained model separate attacks from normal traffic, and how should its mistakes be explained?</p>
        </section>
        <section className="panel readout" aria-labelledby="objectives-title">
          <h3 className="section-title" id="objectives-title">Objectives</h3>
          <ol className="objectives">{OBJECTIVES.map((text) => <li key={text}>{text}</li>)}</ol>
        </section>
      </div>

      <ol className="process">{stages.map(([Icon, title, text], i) => (
        <li key={title}><div><Icon size={23} aria-hidden="true" /> <span>0{i + 1}</span></div>
          <h3 className="section-title">{title}</h3><p>{text}</p></li>
      ))}</ol>

      <ArchitectureDiagram />

      <div className="compare-head detail-select">
        <label htmlFor="about-model">Explore an original model</label>
        <div className="select-wrap"><select id="about-model" value={id} onChange={e => setId(e.target.value)}>
          {MODELS.map(m => <option key={m.id} value={m.id}>{shortModelName(m)}</option>)}
        </select><ChevronDown size={18} aria-hidden="true" /></div>
      </div>
      <div className="duo">
        <section className="panel readout">
          <h3 className="section-title">{settings.n_estimators ? "Random forest" : "Decision tree"}</h3>
          <p>{settings.n_estimators
            ? `The forest combines ${settings.n_estimators} trees trained on different samples. Each tree estimates how likely each label is. The forest averages the estimates and chooses the higher one.`
            : "A tree asks a series of questions about a connection, such as whether its byte count is below a learned threshold. The final group of examples determines the prediction."}</p>
          <p>Each path has at most {settings.max_depth ?? "unlimited"} decisions. Each final group, called a leaf, needs at least {settings.min_samples_leaf} training {settings.min_samples_leaf === 1 ? "example" : "examples"}.</p>
          <h4>Most influential inputs during training</h4>
          <ul className="importance">{inputs.slice(0, 4).map(input =>
            <li key={input.input}><span title={input.input}>{input.label}</span><span>{(input.share * 100).toFixed(1)}%</span>
              <div aria-hidden="true"><span style={{width: (input.share * 100) + "%"}} /></div></li>
          )}</ul>
          <p>These shares measure how much each input helped separate labels across the model. They cannot explain the cause of a specific flag. <a href="#/performance">Full list on Model Performance</a>.</p>
        </section>
        <section className="panel readout"><h3 className="section-title">Required CSV columns · {model.inputs.length}</h3>
          <p>Use these exact headers in any order. Extra columns, including IDs and labels, never influence the prediction.</p>
          <dl className="dictionary">{model.inputs.map(name => <div key={name}>
            <dt><code>{name}</code></dt><dd>{COLUMN_HELP[name].join(" · ")}</dd>
          </div>)}</dl>
          {model.inputs.length === 9 && <p>The model converts each known text category into a yes or no column. Uploads with unfamiliar values need correction.</p>}
          <a href="#/analyze">Try a CSV <ArrowRight size={16} aria-hidden="true" /></a>
        </section>
      </div>

      <section className="panel readout future" aria-labelledby="future-title">
        <h3 className="section-title" id="future-title"><Lightbulb size={20} aria-hidden="true" /> Future work</h3>
        <p>Ideas deliberately left out of this version. None of them is built.</p>
        <dl className="future-list">{FUTURE.map(([title, text]) => (
          <div key={title}><dt>{title}</dt><dd>{text}</dd></div>
        ))}</dl>
      </section>

      <section className="panel readout limits source-details" aria-labelledby="source-title">
        <h3 className="section-title" id="source-title">Where the data comes from</h3>
        <dl className="source-list">
          <div><dt>Dataset</dt><dd>NSL-KDD (2009), Canadian Institute for Cybersecurity, University of New Brunswick: an improved KDD Cup 1999 dataset with duplicate records removed.</dd></div>
          <div><dt>File used</dt><dd><code>KDDTrain+.txt</code>, all {formatCount(total)} records. The connections come from a simulated military network recorded in 1998.</dd></div>
          <div><dt>Our split</dt><dd>{formatCount(train.total)} records for training ({percent(train.Suspicious, train.total)} attacks) and {formatCount(HELDOUT_SET.records)} for retrospective comparison ({percent(HELDOUT_SET.attacks, HELDOUT_SET.records)} attacks), seed {BENCHMARK.seed}.</dd></div>
          <div><dt>Clean test</dt><dd>We used the {formatCount(ML_RESULTS.independent.rows)} records in <code>KDDTest+.txt</code> once for the original four models and the 16-input model. The 40-input model has retrospective results only.</dd></div>
          <div><dt>Attack categories</dt><dd>Grouped as in the KDD Cup 1999 list <code>training_attack_types</code> (UCI KDD Archive), on Attack Statistics.</dd></div>
          <div><dt>Terms of use</dt><dd>The dataset may be redistributed and mirrored, but any use must cite NSL-KDD and the paper listed under Citation.</dd></div>
          <div><dt>Citation</dt><dd>M. Tavallaee, E. Bagheri, W. Lu and A. Ghorbani, <cite>A Detailed Analysis of the KDD CUP 99 Data Set</cite>, IEEE Symposium on Computational Intelligence for Security and Defense Applications (CISDA), 2009.</dd></div>
        </dl>
        <p>A model can miss attacks that look like ordinary traffic in a single connection. Modern networks can also behave very differently. This classroom tool analyzes files locally. It cannot monitor a network, block traffic or confirm an attack type.</p>
      </section>
    </article>
  );
}
