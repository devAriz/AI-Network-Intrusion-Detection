import { ChevronDown } from "lucide-react";
import { ATTACK_STATS, formatCount, getModel, HELDOUT_SET, listInWords, MODELS, shortModelName } from "../overview.js";
import {
  ATTACK_INFO, CATEGORY_INFO, categoriesFor, FEW_RECORDS, findType, neverCaught, TOTAL_ATTACKS,
} from "../attacks.js";
import { pickSource, trafficSources } from "../stats.js";
import { ShapeIcon } from "./Breakdown.jsx";
import TrafficStats from "./TrafficStats.jsx";
import CountUp from "./CountUp.jsx";

// "On this page" links move focus as well as scrolling, without changing the page address
// (the address holds the current page, #/attacks).
function jumpTo(event, id) {
  event.preventDefault();
  const target = document.getElementById(id);
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  target?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
  if (target && !target.hasAttribute("tabindex")) target.setAttribute("tabindex", "-1");
  target?.focus({ preventScroll: true });
}

const NUMBER_WORDS = ["no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"];
const inWords = (n) => NUMBER_WORDS[n] ?? formatCount(n);
const records = (n) => `${formatCount(n)} ${n === 1 ? "record" : "records"}`;

// One bar per row, split by the model's label: amber for attacks it labelled Suspicious
// (caught), blue for attacks it labelled Normal (missed). Its length is always the whole
// type, so rows of different sizes can be compared by share; the counts sit beside it.
function SplitBar({ caught, total, size = "type" }) {
  return (
    <div className={`split-bar is-${size}`} aria-hidden="true">
      {caught > 0 && <span className="split-caught" style={{ flexGrow: caught }} />}
      {caught < total && <span className="split-missed" style={{ flexGrow: total - caught }} />}
    </div>
  );
}

// The selected model's totals on the held-out set: attacks caught and missed, and the
// false alarms it raised among normal records.
function Headline({ model }) {
  const r = model.heldout;
  return (
    <dl className="result-counts">
      <div className="is-suspicious">
        <dt><ShapeIcon label="Suspicious" />Caught</dt>
        <dd className="count-value"><CountUp value={r.true_positives} /> <span className="count-of">of {formatCount(TOTAL_ATTACKS)}</span></dd>
        <dd className="count-share">attacks labelled Suspicious</dd>
      </div>
      <div className="is-normal">
        <dt><ShapeIcon label="Normal" />Missed</dt>
        <dd className="count-value"><CountUp value={r.false_negatives} /> <span className="count-of">of {formatCount(TOTAL_ATTACKS)}</span></dd>
        <dd className="count-share">attacks labelled Normal</dd>
      </div>
      <div>
        <dt>False alarms</dt>
        <dd className="count-value"><CountUp value={r.false_positives} /> <span className="count-of">of {formatCount(HELDOUT_SET.normal)}</span></dd>
        <dd className="count-share">normal records labelled Suspicious</dd>
      </div>
    </dl>
  );
}

// "It caught at least one record of 7 of the 18 attack types. It caught nothing of the
// other 11, among them nmap (245 records), ..."
function Summary({ modelId }) {
  const types = ATTACK_STATS.types.length;
  const never = neverCaught(modelId);
  const caughtSome = types - never.length;
  const named = never.slice(0, 3).map((t) => `${t.attack_type} (${records(t.total)})`);
  return (
    <p className="attack-summary">
      {never.length === 0
        ? `It caught at least one record of every one of the ${types} attack types in the test set.`
        : <>
            It caught at least one record of {caughtSome} of the {types} attack types in the test set.
            It caught nothing of the other {inWords(never.length)}
            {never.length <= 3 ? `: ${listInWords(named)}.` : `, among them ${listInWords(named)}.`}
          </>}
    </p>
  );
}

function AttackTable({ modelId, selected, onSelect }) {
  const categories = categoriesFor(modelId);
  // Attack types of each kind that the test set doesn't have at all (see the note below).
  const unmeasured = (category) => ATTACK_STATS.absent.filter((a) => a.category === category);
  return (
    <div className="table-wrap attack-wrap">
      <table className="table attack-table">
        <caption className="visually-hidden">
          Attacks caught and missed by the selected model, by kind and type of attack. Select a type
          to see what it is and how every model did.
        </caption>
        <thead>
          <tr>
            <th scope="col">Kind and type of attack</th>
            <th scope="col" className="num col-records">Records</th>
            <th scope="col" className="col-bar">Caught and missed</th>
            <th scope="col" className="num col-count">Caught</th>
          </tr>
        </thead>
        {categories.map((c) => (
          <tbody key={c.id}>
            <tr className="category-row">
              <th scope="rowgroup">
                <span className="category-name">{CATEGORY_INFO[c.id].name}</span>
                <span className="category-meaning">{CATEGORY_INFO[c.id].meaning}</span>
                {unmeasured(c.id).length > 0 && (
                  <span className="category-unmeasured">
                    Not measured: {listInWords(unmeasured(c.id).map((a) => a.attack_type))} (
                    {records(unmeasured(c.id).reduce((sum, a) => sum + a.records, 0))}) aren&apos;t
                    in the test set.
                  </span>
                )}
              </th>
              <td className="num col-records">{formatCount(c.total)}</td>
              <td className="col-bar">
                <SplitBar caught={c.caughtNow} total={c.total} size="category" />
                <span className="bar-count">{formatCount(c.caughtNow)} of {formatCount(c.total)} caught</span>
              </td>
              <td className="num col-count">{formatCount(c.caughtNow)} of {formatCount(c.total)}</td>
            </tr>
            {c.types.map((t) => {
              const isSelected = t.attack_type === selected;
              const classes = [isSelected && "is-selected", t.total < FEW_RECORDS && "is-few"].filter(Boolean).join(" ");
              return (
                <tr key={t.attack_type} className={classes || undefined} onClick={() => onSelect(t.attack_type)}>
                  <th scope="row" className="type-cell">
                    <button type="button" className="type-button" aria-pressed={isSelected}
                      onClick={(event) => {
                        event.stopPropagation();
                        onSelect(t.attack_type);
                      }}>
                      {t.attack_type}
                    </button>
                  </th>
                  <td className="num col-records">{formatCount(t.total)}</td>
                  <td className="col-bar">
                    <SplitBar caught={t.caughtNow} total={t.total} />
                    <span className="bar-count">{formatCount(t.caughtNow)} of {formatCount(t.total)} caught</span>
                  </td>
                  <td className="num col-count">{formatCount(t.caughtNow)} of {formatCount(t.total)}</td>
                </tr>
              );
            })}
          </tbody>
        ))}
      </table>
    </div>
  );
}

// The selected attack type: what it is, and how each of the four models did on it.
function TypeInspector({ name, modelId }) {
  const t = findType(name);
  const category = CATEGORY_INFO[t.category];
  return (
    <section className="inspector attack-inspector" aria-labelledby="attack-inspector-title">
      <h3 id="attack-inspector-title" className="section-title">Selected attack type</h3>
      <div aria-live="polite">
        <p className="attack-name">{t.attack_type}</p>
        <p className="attack-category">{category.name}: {category.meaning}.</p>
        <p className="attack-text">{ATTACK_INFO[t.attack_type] ?? "Another attack type in NSL-KDD."}</p>
        <p className="attack-share">
          {records(t.total)} in the test set, of its {formatCount(TOTAL_ATTACKS)} attacks.
        </p>
        {t.total < FEW_RECORDS && (
          <p className="hidden-note">
            Too few records to say how well a model handles this type: one record more or less
            changes its share a lot.
          </p>
        )}
      </div>
      <p className="values-heading">Caught by each model</p>
      <ul className="model-catches">
        {MODELS.map((m) => (
          <li key={m.id} className={m.id === modelId ? "is-current" : undefined}>
            <span className="model-catch-name">
              {m.name}
              {m.id === modelId && <span className="visually-hidden"> (selected)</span>}
            </span>
            <SplitBar caught={t.caught[m.id]} total={t.total} size="small" />
            <span className="model-catch-count">{formatCount(t.caught[m.id])} of {formatCount(t.total)}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

// Attack types in the dataset that never reach the held-out set, so this page can't
// measure them.
function AbsentNote() {
  const absent = ATTACK_STATS.absent;
  if (absent.length === 0) return null;
  const kinds = [...new Set(absent.map((a) => a.category))];
  const biggest = absent[0];
  // "neptune (41,214 records), smurf (2,646), teardrop (892) and land (18)"
  const listed = listInWords(absent.map((a, i) => `${a.attack_type} (${i === 0 ? records(a.records) : formatCount(a.records)})`));
  return (
    <aside className="note attack-note" aria-label="Attack types not in the test set">
      <strong>Not in the test set.</strong> The dataset also has {listed}, but none of them
      appear in the held-out records
      {kinds.length === 1 && absent.length > 1 && `; all ${inWords(absent.length)} are ${CATEGORY_INFO[kinds[0]].kind}`}.
      The split kept records with the same duration and byte counts together, and every record
      of these types went to training. So this page can&apos;t say how the models handle them,
      although {biggest.attack_type} alone makes up {records(biggest.records)} of the dataset.
    </aside>
  );
}

export default function AttacksPage({ state, overview, analyze, comparison }) {
  const model = getModel(state.modelId);
  const sources = trafficSources(overview, analyze);
  const source = pickSource(sources, state.source);
  // On narrow screens the details panel sits below the table, so bring it into view.
  function select(name) {
    state.actions.setSelected(name);
    if (window.matchMedia("(max-width: 1040px)").matches) {
      const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      requestAnimationFrame(() => document.querySelector(".attack-inspector")
        ?.scrollIntoView({ behavior: smooth ? "smooth" : "auto", block: "start" }));
    }
  }
  return (
    <div className="attacks">
      <header className="analyze-head">
        <h2 className="page-title">Attack Statistics</h2>
        <p className="lede">
          Two kinds of numbers. First, what a model flagged in the data you are looking at. Second,
          which kinds of attack each model catches and misses on {formatCount(HELDOUT_SET.records)}{" "}
          labelled test records, where the true answers are known.
        </p>
        <nav className="page-jump" aria-label="On this page">
          <a href="#traffic-title" onClick={(event) => jumpTo(event, "traffic-title")}>Predictions in your data</a>
          <a href="#history-title" onClick={(event) => jumpTo(event, "history-title")}>Known attack types in test data</a>
        </nav>
      </header>

      <TrafficStats sources={sources} source={source} onSource={state.actions.setSource} comparison={comparison} />

      <header className="history-head">
        <h3 id="history-title" className="page-subtitle" tabIndex={-1}>Known attack types in labelled test data</h3>
        <p className="lede">
          This retrospective comparison covers {formatCount(HELDOUT_SET.records)} held-out KDDTrain+ records,
          including {formatCount(TOTAL_ATTACKS)} labelled attacks. The counts describe the four original
          models. See Model Performance for the clean KDDTest+ results.
        </p>
      </header>

      <div className="setting attack-setting">
        <label className="setting-label" htmlFor="attack-model">Model</label>
        <div className="select-wrap">
          <select id="attack-model" value={model.id} onChange={(event) => state.actions.setModelId(event.target.value)}>
            {MODELS.map((m) => <option key={m.id} value={m.id}>{shortModelName(m)}</option>)}
          </select>
          <ChevronDown size={18} aria-hidden="true" />
        </div>
      </div>

      <section className="results attack-results" aria-labelledby="attack-results-title">
        <h3 id="attack-results-title" className="section-title">{model.name} on the test set</h3>
        <Headline model={model} />
        <Summary modelId={model.id} />
        <p className="attack-legend">
          <span><ShapeIcon label="Suspicious" /> Caught: labelled Suspicious</span>
          <span><ShapeIcon label="Normal" /> Missed: labelled Normal</span>
          <span className="legend-few">Faded rows: fewer than {FEW_RECORDS} records</span>
        </p>
        <div className="attack-body">
          <AttackTable modelId={model.id} selected={state.selected} onSelect={select} />
          <TypeInspector name={state.selected} modelId={model.id} />
        </div>
        <p className="table-key">
          Each bar is one kind or type of attack in the test set: the amber part was caught, the
          blue part missed. Categories follow the KDD Cup 1999 attack list.
        </p>
      </section>

      <AbsentNote />
      <aside className="note attack-note" aria-label="Why were many attacks missed?">
        <strong>Why were many attacks missed?</strong> This project did not test the cause. One
        thing we can see is the split: it keeps identical records together, so some kinds of
        attack went almost entirely to the test set. Only 3 of the 53 password-guessing records
        were left for training, and the test&apos;s nmap scans (UDP probes of 100–215 bytes)
        barely appear in training, where nmap is mostly 8-byte pings. These are also few
        distinct examples: the 245 nmap records have only 3 different sets of values, and the 50
        password guesses only 3. No test record has the same duration and byte counts as any
        training record, so every test record is a pattern the models have never seen.
      </aside>
    </div>
  );
}
