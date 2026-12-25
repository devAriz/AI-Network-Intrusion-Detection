import { useMemo, useRef } from "react";
import { ChevronDown, ChevronLeft, ChevronRight, Download, Search, X } from "lucide-react";
import { COLUMN_LABELS, formatCell, formatCount, getFile, getModel, HELDOUT_SET } from "../overview.js";
import { isUpgraded, ML_EXAMPLE, upgradeSummary } from "../mlCatalog.js";
import { SERVER_DOWN } from "../api.js";
import { useExamples } from "../useAnalyzeState.js";
import { sentence } from "../explainError.js";
import saveTextFile, { baseName, filteredCsv } from "../download.js";
import {
  ALERT_PAGE_SIZE, visibleRows, describeColumns, filterCounts, filterTraffic, groupAlerts, hasAlertDetails,
  inputText, orderAlerts, ORDERS, plural, rowList, TRAFFIC_FILTERS, trafficValues,
} from "../alerts.js";
import { ShapeIcon } from "./Breakdown.jsx";
import CountUp from "./CountUp.jsx";
import BusyBar from "./BusyBar.jsx";
import WhyFlagged, { EXPLAINED_MODEL } from "./WhyFlagged.jsx";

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

// Keep the three shared measurements visible across cards. A full record
// can have forty inputs, so reveal the rest on request for that record only.
function CardInputs({ cells, inputs }) {
  if (inputs.length <= 9) return <InputValues cells={cells} inputs={inputs} />;
  const otherInputs = inputs.slice(3);
  return (
    <>
      <InputValues cells={cells} inputs={inputs.slice(0, 3)} />
      <details className="card-fields">
        <summary>Show {otherInputs.length} more inputs</summary>
        <InputValues cells={cells} inputs={otherInputs} />
      </details>
    </>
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
      <CardInputs cells={cells} inputs={columns.inputs} />
      {columns.others.length > 0 && (
        columns.others.length > 9
          ? <details className="card-fields">
              <summary>{columns.others.length} extra columns in this file</summary>
              <ExtraValues cells={cells} others={columns.others} />
            </details>
          : <ExtraValues cells={cells} others={columns.others} />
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
      <CardInputs cells={result.rows[group.rows[0] - 1]} inputs={columns.inputs} />
      <p className="group-rows">
        {capitalize(rowList(group.rows))}
        {ids && <> · {ids.join(", ")}</>}
      </p>
    </li>
  );
}

const otherName = (name, index) =>
  Object.hasOwn(COLUMN_LABELS, name) ? COLUMN_LABELS[name] : name || `Column ${index + 1}`;

function ExtraValues({ cells, others }) {
  return (
    <dl className="values is-muted alert-others">
      {others.map(({ name, index }) => (
        <div key={`${name}-${index}`}>
          <dt title={name}>{otherName(name, index)}</dt>
          <dd>{cells[index] === "" ? "(empty)" : cells[index]}</dd>
        </div>
      ))}
    </dl>
  );
}

// One line per alert, with the values the model read. Selecting a row shows its details.
function AlertTable({ result, rows, columns, selectedRow, onSelect, sizeOf }) {
  return (
    <div className="table-wrap" tabIndex={0} role="region" aria-label="Alerts table">
      <table className="table alert-table">
        <caption className="visually-hidden">Matching alerts. Select a row to see its details.</caption>
        <thead>
          <tr>
            <th scope="col" className="num">Row</th>
            {columns.idIndex >= 0 && <th scope="col">ID</th>}
            {columns.inputs.map(({ name }) => (
              <th key={name} scope="col" className={TEXT_COLUMNS.has(name) ? undefined : "num"} title={name}>{COLUMN_LABELS[name] ?? name}</th>
            ))}
            {sizeOf && <th scope="col" className="num" title="How many alerts, this one included, have exactly these inputs">Alerts with these inputs</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const cells = result.rows[row - 1];
            const selected = row === selectedRow;
            return (
              <tr key={row} className={selected ? "is-selected" : undefined} onClick={() => onSelect(row)}>
                <td className="num">
                  <button type="button" className="row-button" id={`alert-row-${row}`} aria-pressed={selected}
                    aria-controls="alert-details" aria-label={`Show details of row ${row}`}
                    onClick={(event) => {
                      event.stopPropagation();
                      onSelect(row);
                    }}>{row}</button>
                </td>
                {columns.idIndex >= 0 && <td>{cells[columns.idIndex]}</td>}
                {columns.inputs.map(({ name, index }) => (
                  <td key={name} className={TEXT_COLUMNS.has(name) ? undefined : "num"}>{formatCell(inputText(cells, index))}</td>
                ))}
                {sizeOf && <td className="num">{sizeOf(row) > 1 ? formatCount(sizeOf(row)) : "–"}</td>}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
const TEXT_COLUMNS = new Set(["protocol_type", "service", "flag"]);

// Everything about the selected alert: what the model read, the rest of the row, the other
// alerts with the same inputs, and which traffic filters it matches.
function AlertDetails({ result, row, columns, twins }) {
  const cells = result.rows[row - 1];
  const id = columns.idIndex >= 0 ? cells[columns.idIndex] : null;
  const values = trafficValues(result, row, columns);
  const tags = TRAFFIC_FILTERS.filter((f) => f.test(values));
  const others = twins ? twins.filter((r) => r !== row) : [];
  return (
    <section className="inspector" id="alert-details" tabIndex={result.header.length >= 16 ? 0 : -1} aria-labelledby="alert-details-title">
      <h4 id="alert-details-title" className="section-title">Alert details</h4>
      <div aria-live="polite">
        <p className="inspector-head">
          <span className="inspector-row">Row {row}</span>
          <span className="inspector-of">of {formatCount(result.rows.length)}</span>
          {id && <span className="inspector-id">{id}</span>}
        </p>
        <p className="inspector-class is-suspicious"><ShapeIcon label="Suspicious" /> Flagged <strong>Suspicious</strong></p>
      </div>
      <p className="values-heading">Read by this model</p>
      <InputValues cells={cells} inputs={columns.inputs} />
      <WhyFlagged modelId={result.model.id} inputs={result.inputs}
        values={columns.inputs.map(({ index }) => inputText(cells, index))} />
      {columns.others.length > 0 && (
        <>
          <p className="values-heading">Also in the file</p>
          <ExtraValues cells={cells} others={columns.others} />
        </>
      )}
      {tags.length > 0 && (
        <p className="detail-tags">Traffic: {tags.map((f) => <span key={f.id} className="tag">{f.label}</span>)}</p>
      )}
      {twins && (
        <p className="detail-twins">
          {others.length === 0 ? "No other alert has exactly these inputs."
            : `${capitalize(plural(others.length, "other alert has", "other alerts have", formatCount))} exactly these inputs: ${rowList(others)}.`}
        </p>
      )}
      <button type="button" className="text-button back-to-row"
        onClick={() => document.getElementById(`alert-row-${row}`)?.focus()}>Back to row {row}</button>
    </section>
  );
}

// Traffic filters as toggle buttons, each with the number of alerts it keeps on its own.
function TrafficFilters({ counts, active, onToggle, onClear, disabled }) {
  return (
    <div className="traffic-filters" role="group" aria-label="Traffic filters">
      <span className="filters-label">Filter by traffic</span>
      {TRAFFIC_FILTERS.map((f) => (
        <button key={f.id} type="button" className={active.includes(f.id) ? "chip is-on" : "chip"}
          aria-pressed={active.includes(f.id)} disabled={disabled || (counts[f.id] === 0 && !active.includes(f.id))}
          onClick={() => onToggle(f.id)}>
          {f.label} <span className="chip-count">{formatCount(counts[f.id])}</span>
        </button>
      ))}
      {active.length > 0 && (
        <button type="button" className="text-button clear-filters" onClick={onClear} disabled={disabled}>
          <X size={15} aria-hidden="true" />Clear filters
        </button>
      )}
    </div>
  );
}

// What the model's test results say about its alerts. They describe the model, not the
// file, so they sit in their own note.
function TrustNote({ model }) {
  if (isUpgraded(model.id)) {
    return (
      <aside className="note trust-note" aria-label="How far to trust an alert">
        <strong>How far to trust an alert.</strong> {upgradeSummary(model.id)} Review each
        alert in this file. A flag alone cannot confirm an attack.
      </aside>
    );
  }
  const r = model.heldout;
  const detected = r.true_positives ?? r.tp;
  const falseAlarms = r.false_positives ?? r.fp;
  const missed = r.false_negatives ?? r.fn;
  const attackShare = Math.round((100 * HELDOUT_SET.attacks) / HELDOUT_SET.records);
  return (
    <aside className="note trust-note" aria-label="How far to trust an alert">
      <strong>How far to trust an alert.</strong> The retrospective comparison used{" "}
      {formatCount(HELDOUT_SET.records)} held-out KDDTrain+ records this model never trained on
      (about {attackShare}% attacks). {formatCount(detected)} of the {formatCount(detected + falseAlarms)} records
      it flagged were labelled attacks and {formatCount(falseAlarms)} were false alarms. It also
      missed {formatCount(missed)} of {formatCount(detected + missed)} attacks,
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
  const layout = !details && alerts.layout === "groups" ? "cards" : alerts.layout;
  const grouped = layout === "groups";
  const table = layout === "table";
  const columns = useMemo(() => describeColumns(result), [result]);
  const rows = useMemo(() => visibleRows(result, true), [result]);
  const groups = useMemo(() => groupAlerts(result, rows), [result, rows]);
  const searching = Boolean(alerts.search.trim());
  const filtering = alerts.filters.length > 0;
  const narrowed = searching || filtering;
  const counts = useMemo(() => filterCounts(result, rows, columns), [result, rows, columns]);
  const matches = useMemo(() => {
    const found = searching ? visibleRows(result, true, alerts.search) : rows;
    return filterTraffic(result, found, alerts.filters, columns);
  }, [result, searching, alerts.search, rows, alerts.filters, columns]);
  const items = useMemo(() => {
    if (grouped) return narrowed ? groupAlerts(result, matches) : groups;
    return orderAlerts(result, matches, alerts.order, columns);
  }, [grouped, narrowed, result, matches, groups, alerts.order, columns]);
  // For the table: which alerts share each alert's inputs (the server's pattern numbers).
  const twinsOf = useMemo(() => {
    if (!details) return null;
    const byPattern = new Map(groups.map((g) => [result.patterns[g.rows[0] - 1], g.rows]));
    return (row) => byPattern.get(result.patterns[row - 1]);
  }, [details, groups, result]);
  const pages = Math.max(1, Math.ceil(items.length / ALERT_PAGE_SIZE));
  const page = Math.min(alerts.page, pages - 1);
  const first = page * ALERT_PAGE_SIZE;
  const shown = items.slice(first, first + ALERT_PAGE_SIZE);
  const total = result.predictions.length;
  const order = ORDERS.find((o) => o.id === alerts.order) ?? ORDERS[0];
  const selectedRow = table && shown.length ? (shown.includes(alerts.selectedRow) ? alerts.selectedRow : shown[0]) : null;
  const inputCount = plural(columns.inputs.length, "column", "columns");

  function turnPage(next) {
    alerts.actions.setPage(next);
    const table = listRef.current.querySelector(".table-wrap");
    if (table) table.scrollTop = 0;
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
          <dd className="count-value"><CountUp value={rows.length} /> <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">{result.shares.Suspicious} of the records were flagged Suspicious</dd>
        </div>
        <div className="is-normal">
          <dt><ShapeIcon label="Normal" />Not flagged</dt>
          <dd className="count-value"><CountUp value={result.counts.Normal} /> <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">labelled Normal</dd>
        </div>
        {rows.length > 0 && details && (
          <div>
            <dt>Distinct patterns</dt>
            <dd className="count-value"><CountUp value={groups.length} /> <span className="count-of">among {plural(rows.length, "alert", "alerts", formatCount)}</span></dd>
            <dd className="count-share">different values in the {inputCount} this model reads</dd>
          </div>
        )}
      </dl>

      {rows.length === 0 ? (
        <p className="empty-line">
          {total === 1 ? "The only record was not" : `None of the ${formatCount(total)} records were`} flagged
          Suspicious by {result.model.name}, so this model raised no alerts. That does not mean the
          file contains no attacks: models miss some.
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
              <div className="segmented" role="group" aria-label="How to list the alerts">
                <button type="button" aria-pressed={layout === "cards"} onClick={() => alerts.actions.setLayout("cards")}>
                  Each alert
                </button>
                {details && (
                  <button type="button" aria-pressed={grouped} onClick={() => alerts.actions.setLayout("groups")}>
                    Group by inputs
                  </button>
                )}
                <button type="button" aria-pressed={table} onClick={() => alerts.actions.setLayout("table")}>
                  Table
                </button>
              </div>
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
          <TrafficFilters counts={counts} active={alerts.filters} onToggle={alerts.actions.toggleFilter}
            onClear={alerts.actions.clearFilters} disabled={stale} />
          <div className="matching-records">
            <p className="explorer-count" role="status">
              {grouped && narrowed && `${formatCount(matches.length)} of ${formatCount(rows.length)} alerts match. `}
              {grouped
                ? `${plural(items.length, "pattern", "patterns", formatCount)}, largest group first`
                : `${narrowed ? formatCount(matches.length) + " of " : ""}${plural(rows.length, "alert", "alerts", formatCount)}, ${order.id === "file" ? "in file order" : order.label.toLowerCase()}`}
            </p>
            {narrowed && matches.length > 0 && (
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
          {!table && result.model.id === EXPLAINED_MODEL && (
            <p className="table-key">To see why a record was flagged, choose <strong>Table</strong> and select its row.</p>
          )}
          {items.length === 0 && (
            <p className="empty-line">No alerts match{filtering ? " these filters" : ""}.{" "}
              <button type="button" className="text-button" onClick={alerts.actions.clearFilters}>
                Clear {filtering && searching ? "search and filters" : filtering ? "filters" : "search"}
              </button>
            </p>
          )}
          {table && shown.length > 0 && columns.inputs.length > 9 && (
            <p className="table-key">Scroll across for more columns or select a row to read its values together.</p>
          )}
          {table ? (
            shown.length > 0 && (
              <div className={result.header.length >= 16 ? "results-body wide-records" : "results-body"} ref={listRef} tabIndex={-1}>
                <AlertTable result={result} rows={shown} columns={columns} selectedRow={selectedRow}
                  onSelect={(row) => {
                    alerts.actions.selectRow(row);
                    // On a narrow screen the details are below the table, so go there.
                    if (window.matchMedia("(max-width: 900px)").matches) {
                      requestAnimationFrame(() => document.getElementById("alert-details")?.focus());
                    }
                  }} sizeOf={twinsOf && ((row) => twinsOf(row).length)} />
                <AlertDetails key={selectedRow} result={result} row={selectedRow} columns={columns} twins={twinsOf && twinsOf(selectedRow)} />
              </div>
            )
          ) : (
            <ol className="alert-list" ref={listRef} tabIndex={-1} aria-label={grouped ? "Alert groups" : "Matching alerts"}>
              {shown.map((item) => (grouped
                ? <GroupCard key={item.rows[0]} result={result} group={item} columns={columns} />
                : <AlertCard key={item} result={result} row={item} columns={columns} />))}
            </ol>
          )}
          <Pager page={page} pages={pages} first={first} count={shown.length} total={items.length}
            onPage={turnPage} />
        </>
      )}

      <TrustNote model={getModel(result.model.id)} />
      <p className="table-key">
        Suspicious is the model&apos;s flag, not a confirmed attack. Cards and the table show the values
        the model read; other columns from your file are listed with them. Traffic filters describe the
        values only; they don&apos;t say why a record was flagged.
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
  // The 400-record sample has nine inputs. Only offer compatible examples here.
  const upgraded = isUpgraded(model.id);
  const demo = examples?.find((e) => upgraded ? e.id === ML_EXAMPLE.id : e.file === getFile(model.demo_dataset).path);
  const sample = !upgraded && examples?.find((e) => e.file === getFile("sample").path);
  return (
    <section className="start" aria-labelledby="start-title">
      <h3 id="start-title" className="section-title">No file analyzed yet</h3>
      <p className="start-text">
        This page lists every record a model flags Suspicious, so you can review them one at a
        time. Start with an example, or analyze your own file first.
      </p>
      <div className="start-choices">
        <button type="button" className="start-choice is-primary" disabled={!demo} onClick={() => actions.loadExample(demo)}>
          <strong>Show alerts for the {upgraded ? "training example" : "classroom demo"}</strong>
          <span>{demo ? `${demo.file.split("/").pop()}: ${demo.description}` : examples ? "Unavailable" : "Loading…"}</span>
        </button>
        {!upgraded && (
          <button type="button" className="start-choice" disabled={!sample} onClick={() => actions.loadExample(sample)}>
            <strong>Show alerts for the held-out sample</strong>
            <span>{sample ? `${sample.file.split("/").pop()}: ${sample.description}` : examples ? "Unavailable" : "Loading…"}</span>
          </button>
        )}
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
  else if (result) body = <AlertList key={result.analysisId} analyze={analyze} alerts={alerts} />;
  else if (running) body = <p className="results-empty" role="status">Analyzing {file?.name ?? "the file"} with {model.name}…<BusyBar /></p>;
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
