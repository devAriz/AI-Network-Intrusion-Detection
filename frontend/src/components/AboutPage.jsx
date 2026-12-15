import { useState } from "react";
import { ArrowRight, ChevronDown, FileSpreadsheet, Split, Trees, ScanSearch } from "lucide-react";
import { BENCHMARK, COLUMN_HELP, DEFAULT_MODEL_ID, HELDOUT_SET, MODELS, formatCount, getModel } from "../overview.js";

export default function AboutPage() {
  const [id, setId] = useState(DEFAULT_MODEL_ID);
  const model = getModel(id);
  const { settings, top_inputs: inputs } = BENCHMARK.details[id];
  const train = BENCHMARK.training;
  const stages = [
    [FileSpreadsheet, "Prepare", "Each CSV row describes one recorded connection. We check the required fields and keep genuine zero values."],
    [Split, "Separate", "Connections with the same duration and byte counts stay together. We reserve " + formatCount(HELDOUT_SET.records) + " rows for testing."],
    [Trees, "Train", "We learn from " + formatCount(train.total) + " labeled examples. Five validation rounds compare settings within this training set."],
    [ScanSearch, "Predict", "A saved model labels each new row Normal or Suspicious. A person should review each flag before drawing conclusions."],
  ];
  return (
    <article className="about-model">
      <header className="intro"><div>
        <h2 className="page-title">About the Model</h2>
        <p className="lede">How a recorded connection becomes a prediction.</p>
      </div><a className="button button-outline" href="#/performance">Compare models <ArrowRight size={17} aria-hidden="true" /></a></header>
      <ol className="process">{stages.map(([Icon, title, text], i) => (
        <li key={title}><div><Icon size={23} aria-hidden="true" /> <span>0{i + 1}</span></div>
          <h3 className="section-title">{title}</h3><p>{text}</p></li>
      ))}</ol>
      <div className="compare-head detail-select">
        <label htmlFor="about-model">Explore a model</label>
        <div className="select-wrap"><select id="about-model" value={id} onChange={e => setId(e.target.value)}>
          {MODELS.map(m => <option key={m.id} value={m.id}>{m.name}</option>)}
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
            <li key={input.input}><code>{input.input}</code><span>{(input.importance * 100).toFixed(1)}%</span>
              <div aria-hidden="true"><span style={{width: (input.importance * 100) + "%"}} /></div></li>
          )}</ul>
          <p>These shares measure how much each input helped separate labels across the model. They cannot explain the cause of a specific flag.</p>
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
      <section className="panel readout limits">
        <h3 className="section-title">Where the data comes from</h3>
        <p>We use all {formatCount(train.total + HELDOUT_SET.records)} rows of NSL-KDD’s KDDTrain+.txt. These examples come from simulated network activity in 1998. The test set is a grouped portion of this file, separate from the official KDDTest+ file.</p>
        <p>A model can miss attacks that look like ordinary traffic in a single connection. Modern networks can also behave very differently. This classroom tool analyzes files locally. It cannot monitor a network, block traffic or confirm an attack type.</p>
        <p>Source: Canadian Institute for Cybersecurity, University of New Brunswick, NSL-KDD. M. Tavallaee, E. Bagheri, W. Lu and A. Ghorbani, <cite>A Detailed Analysis of the KDD CUP 99 Data Set</cite>, IEEE CISDA, 2009.</p>
      </section>
    </article>
  );
}
