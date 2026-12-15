import { useMemo, useRef } from "react";
import { ChevronDown, ChevronLeft, ChevronRight, Download, Search } from "lucide-react";
import { COLUMN_LABELS, formatCell, formatCount, getFile, getModel, HELDOUT_SET } from "../overview.js";
import { SERVER_DOWN } from "../api.js";
import { useExamples } from "../useAnalyzeState.js";
import { sentence } from "../explainError.js";
import saveTextFile, { baseName, filteredCsv } from "../download.js";
import {
  ALERT_PAGE_SIZE, visibleRows, describeColumns, groupAlerts, hasAlertDetails, inputText, orderAlerts,
  ORDERS, plural, rowList,
} from "../alerts.js";
import { ShapeIcon } from "./Breakdown.jsx";

const capitalize = (text) => text.charAt(0).toUpperCase() + text.slice(1);

// The columns the model read, as a small grid of labelled values.
function InputValues({ cells, inputs }) {
  return (
    <dl className="values">
      {inputs.map(({ name, index }) => (
        <div key={name}>
          <dt title={name}>{COLUMN_LABELS[name] ?? name}</dt>
          <dd>{formatCell(inputText(cells, index))}</dd>
        </div>
      ))}
    </dl>
  );
}

function AlertCard({ result, row, columns }) {
  const cells = result.rows[row - 1];
  const id = columns.idIndex >= 0 ? cells[columns.idIndex] : null;
  return (
    <li className="alert-card" aria-label={`Alert: row ${row}${id ? `, ${id}` : ""}`}>
      <p className="alert-head">
        <ShapeIcon label="Suspicious" />
        <span className="alert-row">Row {row}</span>
        <span className="inspector-of">of {formatCount(result.rows.length)}</span>
        {id && <span className="inspector-id">{id}</span>}
      </p>
      <InputValues cells={cells} inputs={columns.inputs} />
      {columns.others.length > 0 && (
        <dl className="values is-muted alert-others">
          {columns.others.map(({ name, index }) => (
            <div key={`${name}-${index}`}>
              <dt>{Object.hasOwn(COLUMN_LABELS, name) ? COLUMN_LABELS[name] : name || `Column ${index + 1}`}</dt>
              <dd>{cells[index] === "" ? "(empty)" : cells[index]}</dd>
            </div>
          ))}
        </dl>
      )}
    </li>
  );
}

function GroupCard({ result, group, columns }) {
  const n = group.rows.length;
  const title = n === 1 ? "1 alert" : `${formatCount(n)} alerts with these inputs`;
  const ids = columns.idIndex >= 0 && n <= 12 ? group.rows.map((row) => result.rows[row - 1][columns.idIndex]) : null;
  return (
    <li className="alert-card is-group" aria-label={title}>
      <p className="alert-head">
        <ShapeIcon label="Suspicious" />
        <span className="alert-row">{title}</span>
      </p>
      <InputValues cells={result.rows[group.rows[0] - 1]} inputs={columns.inputs} />
      <p className="group-rows">
        {capitalize(rowList(group.rows))}
        {ids && <> · {ids.join(", ")}</>}
      </p>
    </li>
  );
}

// What the model's test results say about its alerts. They describe the model, not the
// file, so they sit in their own note.
function TrustNote({ model }) {
  const r = model.heldout;
  const attackShare = Math.round((100 * HELDOUT_SET.attacks) / HELDOUT_SET.records);
  return (
    <aside className="note trust-note" aria-label="How far to trust an alert">
      <strong>How far to trust an alert.</strong> When this model was tested on{" "}
      {formatCount(HELDOUT_SET.records)} held-out records it never trained on (about {attackShare}% of
      them attacks), {formatCount(r.true_positives)} of the {formatCount(r.true_positives + r.false_positives)} records
      it flagged were real attacks and {formatCount(r.false_positives)} were false alarms. It also
      missed {formatCount(r.false_negatives)} of {formatCount(r.true_positives + r.false_negatives)} attacks,
      so a file with few or no alerts can still contain attacks. These figures describe the
      model, not this file.
    </aside>
  );
}

function Pager({ page, pages, first, count, total, onPage }) {
  if (pages <= 1) return null;
  return (
    <div className="pager">
      <span aria-live="polite">{formatCount(first + 1)}–{formatCount(first + count)} of {formatCount(total)}</span>
      <button type="button" className="icon-button" onClick={() => onPage(page - 1)} disabled={page === 0} aria-label="Previous page">
        <ChevronLeft size={18} aria-hidden="true" />
      </button>
      <button type="button" className="icon-button" onClick={() => onPage(page + 1)} disabled={page >= pages - 1} aria-label="Next page">
        <ChevronRight size={18} aria-hidden="true" />
      </button>
    </div>
  );
}

function AlertList({ analyze, alerts }) {
  const { result, running, model } = analyze;
  const listRef = useRef(null);
  const stale = !analyze.current; // a newer file or model is on its way
  // Grouping and the download need serve_dashboard.py's current version.
  const details = hasAlertDetails(result);
  const grouped = alerts.grouped && details;
  const columns = useMemo(() => describeColumns(result), [result]);
  const rows = useMemo(() => visibleRows(result, true), [result]);
  const groups = useMemo(() => groupAlerts(result, rows), [result, rows]);
  const searching = Boolean(alerts.search.trim());
  const matches = useMemo(() => searching ? visibleRows(result, true, alerts.search) : rows,
    [result, searching, alerts.search, rows]);
  const items = useMemo(() => {
    if (grouped) return searching ? groupAlerts(result, matches) : groups;
    return orderAlerts(result, matches, alerts.order, columns);
  }, [grouped, searching, result, matches, groups, alerts.order, columns]);
  const pages = Math.max(1, Math.ceil(items.length / ALERT_PAGE_SIZE));
  const page = Math.min(alerts.page, pages - 1);
  const first = page * ALERT_PAGE_SIZE;
  const shown = items.slice(first, first + ALERT_PAGE_SIZE);
  const total = result.predictions.length;
  const order = ORDERS.find((o) => o.id === alerts.order) ?? ORDERS[0];
  const inputCount = plural(columns.inputs.length, "column", "columns");

  function turnPage(next) {
    alerts.actions.setPage(next);
    listRef.current.focus();
    listRef.current.scrollIntoView({ block: "start" });
  }

  return (
    <section className={stale ? "results alerts-results is-stale" : "results alerts-results"}
      aria-labelledby="alerts-title" aria-busy={running}>
      <div className="results-head">
        <div>
          <h3 id="alerts-title" className="section-title">Flagged records</h3>
          <p className="results-source">
            Labelled by <strong>{result.model.name}</strong> from <strong>{result.fileName}</strong>.{" "}
            <a href="#/analyze">Change the file or model</a>
            {stale && running && ` Now analyzing ${analyze.file?.name ?? "the file"} with ${model.name}…`}
          </p>
        </div>
        <button type="button" className="button button-primary" disabled={stale || rows.length === 0 || !details}
          onClick={() => saveTextFile(result.alerts_csv, `${baseName(result.fileName)}_alerts.csv`)}>
          <Download size={18} aria-hidden="true" />
          Download alerts CSV
        </button>
      </div>
      {!details && (
        <p className="table-key">
          To group and download the alerts, restart <code>serve_dashboard.py</code> and analyze the
          file again.
        </p>
      )}

      <dl className="result-counts">
        <div className="is-suspicious">
          <dt><ShapeIcon label="Suspicious" />Alerts</dt>
          <dd className="count-value">{formatCount(rows.length)} <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">{result.shares.Suspicious} of the records were flagged Suspicious</dd>
        </div>
        <div className="is-normal">
          <dt><ShapeIcon label="Normal" />Not flagged</dt>
          <dd className="count-value">{formatCount(result.counts.Normal)} <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">labelled Normal</dd>
        </div>
        {rows.length > 0 && details && (
          <div>
            <dt>Distinct patterns</dt>
            <dd className="count-value">{formatCount(groups.length)} <span className="count-of">among {plural(rows.length, "alert", "alerts", formatCount)}</span></dd>
            <dd className="count-share">different values in the {inputCount} this model reads</dd>
          </div>
        )}
      </dl>

      {rows.length === 0 ? (
        <p className="empty-line">
          {total === 1 ? "The only record was not" : `None of the ${formatCount(total)} records were`} flagged
          Suspicious by {result.model.name}, so there is nothing to review in this file.
        </p>
      ) : (
        <>
          <div className="results-toolbar">
            <label className="record-search">
              <Search size={17} aria-hidden="true" />
              <input type="search" value={alerts.search} onChange={(event) => alerts.actions.setSearch(event.target.value)}
                placeholder="Search alerts" aria-label="Search alerts" disabled={stale} />
            </label>
            <div className="explorer-actions">
              {details && (
                <div className="segmented" role="group" aria-label="How to list the alerts">
                  <button type="button" aria-pressed={!grouped} onClick={() => alerts.actions.setGrouped(false)}>
                    Each alert
                  </button>
                  <button type="button" aria-pressed={grouped} onClick={() => alerts.actions.setGrouped(true)}>
                    Group by inputs
                  </button>
                </div>
              )}
              {!grouped && (
                <div className="select-wrap order-select">
                  <label className="visually-hidden" htmlFor="alerts-order">Order</label>
                  <select id="alerts-order" value={order.id} onChange={(event) => alerts.actions.setOrder(event.target.value)}>
                    {ORDERS.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}
                  </select>
                  <ChevronDown size={18} aria-hidden="true" />
                </div>
              )}
            </div>
          </div>
          <div className="matching-records">
            <p className="explorer-count" role="status">
              {grouped && searching && `${formatCount(matches.length)} of ${formatCount(rows.length)} alerts match. `}
              {grouped
                ? `${plural(items.length, "pattern", "patterns", formatCount)}, largest group first`
                : `${searching ? formatCount(matches.length) + " of " : ""}${plural(rows.length, "alert", "alerts", formatCount)}, ${order.id === "file" ? "in file order" : order.label.toLowerCase()}`}
            </p>
            {searching && matches.length > 0 && (
              <button type="button" className="text-button export-matches" disabled={stale}
                onClick={() => saveTextFile(filteredCsv(result, matches), `${baseName(result.fileName)}_alerts_filtered.csv`)}>
                <Download size={15} aria-hidden="true" />Download matching alerts
              </button>
            )}
          </div>
          {grouped && (
            <p className="table-key">
              Alerts with the same values in the {inputCount} this model reads share a card. The
              model always gives the same inputs the same label, so each card is one pattern it
              flags. Other columns, such as an ID or a note, can differ.
            </p>
          )}
          {items.length === 0 && (
            <p className="empty-line">No alerts match.{" "}
              <button type="button" className="text-button" onClick={() => alerts.actions.setSearch("")}>Clear search</button>
            </p>
          )}
          <ol className="alert-list" ref={listRef} tabIndex={-1} aria-label={grouped ? "Alert groups" : "Matching alerts"}>
            {shown.map((item) => (grouped
              ? <GroupCard key={item.rows[0]} result={result} group={item} columns={columns} />
              : <AlertCard key={item} result={result} row={item} columns={columns} />))}
          </ol>
          <Pager page={page} pages={pages} first={first} count={shown.length} total={items.length}
            onPage={turnPage} />
        </>
      )}

      <TrustNote model={getModel(result.model.id)} />
      <p className="table-key">
        Suspicious is the model&apos;s flag, not a confirmed attack. Each card shows the values the model
        read; other columns from your file are listed below them.
      </p>
    </section>
  );
}

// Nothing analysed yet: start with an example, or go and analyze a file.
function StartPanel({ analyze }) {
  const { model, actions } = analyze;
  const { examples, loadError, retry } = useExamples();

  if (examples === false) {
    return (
      <section className="analyze-error" role="alert" aria-labelledby="alerts-server-title">
        <h3 id="alerts-server-title" className="section-title">
          {loadError ? "Examples unavailable" : "The prediction server isn't reachable"}
        </h3>
        <p className="error-message">{loadError || SERVER_DOWN}</p>
        <div className="file-recovery">
          <button type="button" className="button button-outline" onClick={retry}>Retry examples</button>
          <a href="#/analyze">Open Analyze CSV</a>
        </div>
      </section>
    );
  }
  // The classroom demo that fits the selected model, and the real held-out sample.
  const demo = examples?.find((e) => e.file === getFile(model.demo_dataset).path);
  const sample = examples?.find((e) => e.file === getFile("sample").path);
  return (
    <section className="start" aria-labelledby="start-title">
      <h3 id="start-title" className="section-title">No file analyzed yet</h3>
      <p className="start-text">
        This page lists every record a model flags Suspicious, so you can review them one at a
        time. Start with an example, or analyze your own file first.
      </p>
      <div className="start-choices">
        <button type="button" className="start-choice is-primary" disabled={!demo} onClick={() => actions.loadExample(demo)}>
          <strong>Show alerts for the classroom demo</strong>
          <span>{demo ? `${demo.file.split("/").pop()}: ${demo.description}` : examples ? "Unavailable" : "Loading…"}</span>
        </button>
        <button type="button" className="start-choice" disabled={!sample} onClick={() => actions.loadExample(sample)}>
          <strong>Show alerts for the held-out sample</strong>
          <span>{sample ? `${sample.file.split("/").pop()}: ${sample.description}` : examples ? "Unavailable" : "Loading…"}</span>
        </button>
      </div>
      <p className="start-other">
        Model: <strong>{model.name}</strong>. To use your own file or another model,{" "}
        <a href="#/analyze">open Analyze CSV</a>.
      </p>
    </section>
  );
}

function AlertsError({ error, actions }) {
  return (
    <section className="analyze-error" role="alert" aria-labelledby="alerts-error-title">
      <h3 id="alerts-error-title" className="section-title">
        {error.serverDown ? "The prediction server isn't reachable"
          : error.example ? "Example unavailable" : "The last file couldn't be analyzed"}
      </h3>
      {!error.serverDown && (
        <p className="error-context">
          <strong>{error.fileName}</strong> with <strong>{error.modelName}</strong>
        </p>
      )}
      <p className="error-message">{sentence(error.message)}</p>
      <div className="file-recovery">
        {error.retryable && <button type="button" className="button button-outline" onClick={actions.retry}>Try again</button>}
        <a href="#/analyze">Open Analyze CSV</a>
        <button type="button" className="text-button" onClick={actions.clearFile}>Start over</button>
      </div>
    </section>
  );
}

export default function AlertsPage({ analyze, alerts }) {
  const { result, error, running, file, model } = analyze;
  let body;
  if (error) body = <AlertsError error={error} actions={analyze.actions} />;
  else if (result) body = <AlertList analyze={analyze} alerts={alerts} />;
  else if (running) body = <p className="results-empty" role="status">Analyzing {file?.name ?? "the file"} with {model.name}…</p>;
  else body = <StartPanel analyze={analyze} />;

  return (
    <div className="alerts">
      <header className="analyze-head">
        <h2 className="page-title">Alerts</h2>
        <p className="lede">
          Every record the model labelled Suspicious in the file you analyzed, with the values it
          read, so you can decide which ones to look into.
        </p>
      </header>
      {body}
    </div>
  );
}
