import { useRef, useState } from "react";
import { ArrowRight, ChevronDown, ChevronLeft, ChevronRight, Download, FileText, Search, Upload, X } from "lucide-react";
import {
  COLUMN_HELP, COLUMN_LABELS, DEFAULT_MODEL_ID, formatCell, formatCount, getFile, getModel, MODELS, shortModelName,
} from "../overview.js";
import { isUpgraded, ML_EXAMPLE, RECOMMENDED_MODEL, UPGRADED, UPGRADED_HELP, upgradeSummary } from "../mlCatalog.js";
import { RESULT_PAGE_SIZE, useExamples } from "../useAnalyzeState.js";
import { describeColumns, inputText } from "../alerts.js";
import explainError, { sentence, smallerModel } from "../explainError.js";
import { SERVER_DOWN } from "../api.js";
import saveTextFile, { baseName, filteredCsv, firstLines, templateCsv, templateName } from "../download.js";
import { ShapeIcon } from "./Breakdown.jsx";
import CountUp from "./CountUp.jsx";
import BusyBar from "./BusyBar.jsx";
import "../analyze.css";

function ModelStep({ model, onModel }) {
  const upgraded = isUpgraded(model.id);
  const help = upgraded ? UPGRADED_HELP : COLUMN_HELP;
  function downloadTemplate() {
    const record = upgraded ? undefined : getFile(model.demo_dataset).records[0];
    saveTextFile(templateCsv(model, record), templateName(model));
  }

  return (
    <section className="step" aria-labelledby="step-model">
      <h3 id="step-model" className="step-title">
        <span className="step-number" aria-hidden="true">1</span>Choose a model
      </h3>
      <div className="select-wrap">
        <label className="visually-hidden" htmlFor="analyze-model">Model</label>
        <select id="analyze-model" value={model.id} onChange={(event) => onModel(event.target.value)}
          aria-describedby={upgraded ? "model-columns model-evaluation" : "model-columns"}>
          <optgroup label="Original models · 3 or 9 columns">
            {MODELS.map((m) => (
              <option key={m.id} value={m.id}>{shortModelName(m)}</option>
            ))}
          </optgroup>
          <optgroup label="Upgraded models · 16 or 40 columns">
            {UPGRADED.map((m) => (
              <option key={m.id} value={m.id}>{shortModelName(m)}{m.recommended && " · Recommended"}</option>
            ))}
          </optgroup>
        </select>
        <ChevronDown size={18} aria-hidden="true" />
      </div>
      {upgraded && (
        <>
          <p className="model-choice-note">
            {model.recommended && <strong>Recommended based on checks within the training data. </strong>}
            The {model.algorithm.toLowerCase()} flags records with a score of {model.threshold} or higher.
          </p>
          <p className="model-evaluation" id="model-evaluation" role="note">{upgradeSummary(model.id)}</p>
        </>
      )}
      <p className="needs-title" id="model-columns">
        {model.id === DEFAULT_MODEL_ID && "The original Stage 3 model, used by default. "}
        Include all {model.inputs.length} required columns in any order. Extra columns are kept.
      </p>
      {!upgraded && (
        <p className="needs-names">
          {model.inputs.map((column) => <code key={column}>{column}</code>)}
        </p>
      )}
      <div className="template-line">
        <button type="button" className="button button-quiet" onClick={downloadTemplate}>
          <Download size={16} aria-hidden="true" /> Download a template
        </button>
        <span>Includes an optional ID and one {upgraded ? "NSL-KDD training" : "classroom demo"} row. Replace it with your own records.</span>
      </div>
      <details className="needs-details" key={model.id}>
        <summary>{upgraded ? `All ${model.inputs.length} columns and allowed values` : "Column meanings and allowed values"}</summary>
        <dl className={upgraded ? "needs wide-needs" : "needs"} tabIndex={upgraded ? 0 : undefined} aria-label="Required columns">
          {model.inputs.map((column) => (
            <div key={column}>
              <dt><code>{column}</code></dt>
              <dd>{help[column].join(" · ")}</dd>
            </div>
          ))}
        </dl>
      </details>
    </section>
  );
}

function FileStep({ examples, retryExamples, file, running, upgraded, onUpload, onExample, onClear }) {
  const [dragging, setDragging] = useState(false);
  const menuRef = useRef(null);
  const uploadRef = useRef(null);
  const expanded = examples && examples.find((example) => example.id === ML_EXAMPLE.id);
  const choices = upgraded && examples
    ? [...examples].sort((a, b) => Number(b.id === ML_EXAMPLE.id) - Number(a.id === ML_EXAMPLE.id))
    : examples;

  function closeMenu() {
    menuRef.current.open = false;
    menuRef.current.querySelector("summary").focus();
  }

  function pickExample(example) {
    closeMenu();
    onExample(example);
  }

  return (
    <section
      className={dragging ? "step file-step is-dragging" : "step file-step"}
      aria-labelledby="step-file"
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(event) => {
        event.preventDefault();
        setDragging(false);
        onUpload(event.dataTransfer.files[0]);
      }}
    >
      <div className="file-step-head">
        <h3 id="step-file" className="step-title">
          <span className="step-number" aria-hidden="true">2</span>Choose a file
        </h3>
        {file && (
          <button type="button" className="text-button clear-file" onClick={() => {
            onClear();
            uploadRef.current.focus();
          }}>
            <X size={15} aria-hidden="true" />Clear file
          </button>
        )}
      </div>
      <div className="file-actions">
        <label className="button button-primary upload-button">
          <Upload size={18} aria-hidden="true" />
          Upload a CSV
          <input
            ref={uploadRef}
            type="file"
            accept=".csv,text/csv"
            aria-describedby="file-hint"
            className="visually-hidden"
            onChange={(event) => {
              onUpload(event.target.files[0]);
              event.target.value = ""; // so choosing the same file again still uploads it
            }}
          />
        </label>
        {!examples ? (
          <button type="button" className="button button-outline" onClick={retryExamples} disabled={examples === null}>
            {examples === null ? "Loading examples…" : "Retry examples"}
          </button>
        ) : (
        <details className="examples" ref={menuRef} onKeyDown={(event) => {
          if (event.key === "Escape" && menuRef.current.open) {
            event.preventDefault();
            closeMenu();
          }
        }} onBlur={(event) => {
          if (!event.currentTarget.contains(event.relatedTarget)) event.currentTarget.open = false;
        }}>
          <summary className="button button-outline">
            <FileText size={18} aria-hidden="true" />
            Try an example CSV
          </summary>
          <ul className="examples-panel">
            {choices.map((example) => (
              <li key={example.id}>
                <button type="button" onClick={() => pickExample(example)}>
                  <strong>{example.title}</strong>
                  <span>{example.file.split("/").pop()}: {example.description}</span>
                </button>
              </li>
            ))}
          </ul>
        </details>
        )}
      </div>
      <p className="drop-hint" id="file-hint">Or drop a UTF-8 CSV here. Up to 20 MB and 100,000 lines.</p>
      {upgraded && expanded && (
        <p className="model-choice-note">
          Choose <strong>{expanded.title}</strong> for this model. The classroom demos and the original sample have too few columns.
          The models were trained on these records, so the example shows how to use them, not how well they work.
        </p>
      )}
      <p className="file-status" aria-live="polite">
        {running
          ? `Analyzing ${file?.name ?? "the file"}…`
          : file
            ? <>Current file: <strong>{file.name}</strong> ({formatCount(file.size)} bytes)</>
            : "No file chosen yet."}
      </p>
      {expanded && RECOMMENDED_MODEL && (
        <div className="recommended-example">
          <button type="button" className="button button-outline" aria-disabled={running}
            aria-describedby="recommended-description" onClick={() => {
              if (!running) onExample(expanded, RECOMMENDED_MODEL.id);
            }}>
            Try the recommended model on an example <ArrowRight size={16} aria-hidden="true" />
          </button>
          <p id="recommended-description">
            Run the {RECOMMENDED_MODEL.inputs.length}-column {RECOMMENDED_MODEL.algorithm.toLowerCase()} on 400 NSL-KDD training records.
            {file && " This replaces the current analysis."}
          </p>
        </div>
      )}
    </section>
  );
}

function ErrorPanel({ error, model, onRetry, onClear, examples, onExample, onModel }) {
  // The hint is about the model that produced this error, even if another is selected now.
  const errorModel = error.modelId ? getModel(error.modelId) : model;
  const hint = error.serverDown ? null : explainError(error.message, errorModel, error.columns);
  const missing = /^required column '.+?' is missing/.test(error.message);
  const alternative = missing && smallerModel(errorModel, error.columns);
  const expanded = missing && isUpgraded(errorModel.id) && examples && examples.find((e) => e.id === ML_EXAMPLE.id);
  const missingNames = missing && error.columns && errorModel.inputs.filter((name) => !error.columns.includes(name));
  return (
    <section className="analyze-error" role="alert" aria-labelledby="error-title">
      <h3 id="error-title" className="section-title">
        {error.serverDown ? "The prediction server isn't reachable"
          : error.example ? "Example unavailable"
          : error.retryable ? "Analysis interrupted" : "This file can't be analyzed"}
      </h3>
      {!error.serverDown && (
        <p className="error-context">
          <strong>{error.fileName}</strong> with <strong>{error.modelName}</strong>
        </p>
      )}
      <p className="error-message">{sentence(error.message)}</p>
      {hint && <p className="error-hint">{hint}</p>}
      {missingNames?.length > 1 && (
        <details className="needs-details">
          <summary>Show all {missingNames.length} missing columns</summary>
          <p className="needs-names">{missingNames.map((name) => <code key={name}>{name}</code>)}</p>
        </details>
      )}
      {!error.serverDown && !error.retryable && (
        <p className="error-next">
          Nothing was labelled. {alternative
            ? `Your header includes all ${alternative.inputs.length} columns needed by the smaller model below. Switching models checks the same file again.`
            : "Fix the file and upload it again, choose another model, or try an example."}
        </p>
      )}
      {(onRetry || onClear || alternative || expanded) && (
        <div className="file-recovery">
          {alternative && (
            <button type="button" className="button button-outline" onClick={() => onModel(alternative.id)}>
              Use {shortModelName(alternative)}
            </button>
          )}
          {expanded && (
            <button type="button" className="button button-outline" onClick={() => onExample(expanded)}>
              Try the training example
            </button>
          )}
          {onRetry && <button type="button" className="button button-outline" onClick={onRetry}>Try again</button>}
          {onClear && <button type="button" className="text-button" onClick={onClear}>Dismiss</button>}
        </div>
      )}
    </section>
  );
}

function ChangeNote({ change }) {
  if (!change) return null;
  const n = change.rows.length;
  const list = change.rows.slice(0, 6).map((c) => `row ${c.row} is now ${c.to}`).join("; ");
  return (
    <p className="change-note" role="status">
      Re-run with {change.toName} (before: {change.fromName}).{" "}
      {n === 0 ? `None of the ${formatCount(change.total)} predictions changed.`
        : `${n} of ${formatCount(change.total)} predictions changed${n <= 6 ? `: ${list}` : ""}.`}
    </p>
  );
}

function ResultInspector({ result, row, columns }) {
  const values = result.rows[row - 1];
  if (!values) return null;
  const prediction = result.predictions[row - 1];
  const { inputs, idIndex, others } = columns;
  return (
    <section className="inspector" id="record-inspector" tabIndex={result.header.length >= 16 ? 0 : -1} aria-labelledby="result-inspector-title">
      <h4 id="result-inspector-title" className="section-title">Selected record</h4>
      <div aria-live="polite">
        <p className="inspector-head">
          <span className="inspector-row">Row {row}</span>
          <span className="inspector-of">of {formatCount(result.rows.length)}</span>
          {idIndex >= 0 && <span className="inspector-id">{values[idIndex]}</span>}
        </p>
        <p className="inspector-class">
          <ShapeIcon label={prediction} />
          Predicted <strong>{prediction}</strong>
        </p>
      </div>
      <p className="values-heading">Read by this model</p>
      <dl className="values">
        {inputs.map(({ name, index }) => (
          <div key={name}>
            <dt title={name}>{COLUMN_LABELS[name] ?? name}</dt>
            <dd>{formatCell(inputText(values, index))}</dd>
          </div>
        ))}
      </dl>
      {others.length > 0 && (
        <>
          <p className="values-heading">Also in the file</p>
          <dl className="values is-muted">
            {others.map(({ name, index }) => (
              <div key={`${name}-${index}`}>
                <dt>{Object.hasOwn(COLUMN_LABELS, name) ? COLUMN_LABELS[name] : name || `Column ${index + 1}`}</dt>
                <dd>{values[index] === "" ? "(empty)" : values[index]}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
      <button type="button" className="text-button back-to-row"
        onClick={() => document.getElementById(`inspect-row-${row}`)?.focus()}>Back to row {row}</button>
    </section>
  );
}

function ResultsTable({ result, rows, page, onPage, selectedRow, onSelect, columns, search }) {
  const { header, used } = columns;
  const pages = Math.max(1, Math.ceil(rows.length / RESULT_PAGE_SIZE));
  const first = page * RESULT_PAGE_SIZE;
  const shown = rows.slice(first, first + RESULT_PAGE_SIZE);
  const tableRef = useRef(null);

  function inspect(row) {
    onSelect(row);
    if (window.matchMedia("(max-width: 900px)").matches) {
      requestAnimationFrame(() => document.getElementById("record-inspector")?.focus());
    }
  }

  function turnPage(next) {
    onPage(next);
    tableRef.current.scrollTop = 0;
    tableRef.current.focus();
    tableRef.current.scrollIntoView({ block: "start" });
  }
  return (
    <div className="results-table">
      {shown.length === 0 ? (
        <p className="empty-line">{search.trim() ? "No records match your search and filters."
          : `None of the ${formatCount(result.rows.length)} records were flagged Suspicious.`}</p>
      ) : (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Prediction results" ref={tableRef}>
          <table className="table">
            <caption className="visually-hidden">
              Predictions for {result.fileName}. Select a row to inspect it.
            </caption>
            <thead>
              <tr>
                <th scope="col" className="num">Row</th>
                <th scope="col">Prediction</th>
                {header.map((name, index) => (
                  <th key={`${name}-${index}`} scope="col" className={used.has(index) ? undefined : "is-unused"}
                    title={used.has(index) ? "Read by this model" : "In the file, not read by this model"}>
                    {name || `(column ${index + 1})`}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {shown.map((row) => {
                const prediction = result.predictions[row - 1];
                const selected = row === selectedRow;
                return (
                  <tr key={row} className={selected ? "is-selected" : undefined} onClick={() => inspect(row)}>
                    <td className="num">
                      <button type="button" className="row-button" aria-pressed={selected}
                        id={`inspect-row-${row}`} aria-controls="record-inspector" aria-label={`Inspect row ${row}`}
                        onClick={(event) => {
                          event.stopPropagation();
                          inspect(row);
                        }}>
                        {row}
                      </button>
                    </td>
                    <td>
                      <span className={`prediction is-${prediction.toLowerCase()}`}>
                        <ShapeIcon label={prediction} />
                        {prediction}
                      </span>
                    </td>
                    {result.rows[row - 1].map((value, index) => (
                      <td key={index} className={used.has(index) ? undefined : "is-unused"}>
                        {value}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      {pages > 1 && (
        <div className="pager">
          <span aria-live="polite">
            Results {formatCount(first + 1)}–{formatCount(first + shown.length)} of {formatCount(rows.length)}
          </span>
          <button type="button" className="icon-button" onClick={() => turnPage(page - 1)} disabled={page === 0} aria-label="Previous page">
            <ChevronLeft size={18} aria-hidden="true" />
          </button>
          <button type="button" className="icon-button" onClick={() => turnPage(page + 1)} disabled={page >= pages - 1} aria-label="Next page">
            <ChevronRight size={18} aria-hidden="true" />
          </button>
        </div>
      )}
    </div>
  );
}

function Results({ state }) {
  const { result, running, model, change, selectedRow, suspiciousOnly, search, rows, page, actions } = state;
  const total = result.predictions.length;
  const columns = describeColumns(result);
  const filtered = Boolean(search.trim() || suspiciousOnly);
  // Dimmed, and no download, unless these results belong to the file and model selected now.
  const stale = !state.current;

  function download() {
    saveTextFile(result.csv, `${baseName(result.fileName)}_predictions.csv`);
  }

  return (
    <section className={stale ? "results is-stale" : "results"} aria-labelledby="results-title" aria-busy={running}>
      <div className="results-head">
        <div>
          <h3 id="results-title" className="section-title">
            <span className="step-number" aria-hidden="true">3</span>Results
          </h3>
          <p className="results-source">
            Labelled by <strong>{result.model.name}</strong> from <strong>{result.fileName}</strong>.
            {stale && running && ` Now analyzing ${state.file?.name ?? "the file"} with ${model.name}…`}
          </p>
          {stale && running && <BusyBar />}
        </div>
        <div className="result-actions">
          {!stale && (
            <a href="#/alerts" className="button button-outline">
              View alerts ({formatCount(result.counts.Suspicious)}) <ArrowRight size={16} aria-hidden="true" />
            </a>
          )}
          <button type="button" className="button button-primary" onClick={download} disabled={stale}>
            <Download size={18} aria-hidden="true" />
            Download CSV with predictions
          </button>
        </div>
      </div>
      <ChangeNote change={change} />
      <dl className="result-counts">
        <div>
          <dt>Total records</dt>
          <dd className="count-value"><CountUp value={total} /></dd>
          <dd className="count-share">rows in the file</dd>
        </div>
        <div className="is-suspicious">
          <dt><ShapeIcon label="Suspicious" />Suspicious</dt>
          <dd className="count-value"><CountUp value={result.counts.Suspicious} /> <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">{result.shares.Suspicious} flagged by the model</dd>
        </div>
        <div className="is-normal">
          <dt><ShapeIcon label="Normal" />Normal</dt>
          <dd className="count-value"><CountUp value={result.counts.Normal} /> <span className="count-of">of {formatCount(total)}</span></dd>
          <dd className="count-share">{result.shares.Normal} of the file</dd>
        </div>
      </dl>
      <div className="results-toolbar">
        <label className="record-search">
          <Search size={17} aria-hidden="true" />
          <input type="search" value={search} onChange={(event) => actions.setSearch(event.target.value)}
            placeholder="Search records" aria-label="Search records by value or prediction" disabled={stale} />
        </label>
        <div className="explorer-actions">
          <button type="button" className={suspiciousOnly ? "toggle is-on" : "toggle"} aria-pressed={suspiciousOnly}
            disabled={stale} onClick={() => actions.setFilter(!suspiciousOnly)}>
            <ShapeIcon label="Suspicious" />
            Show suspicious only
          </button>
          {filtered && (
            <button type="button" className="button button-quiet" disabled={stale} onClick={actions.clearFilters}>
              Show all {formatCount(total)} records
            </button>
          )}
        </div>
      </div>
      <div className="matching-records">
        <p className="explorer-count" role="status">
          {filtered ? `Showing ${formatCount(rows.length)}${suspiciousOnly ? " Suspicious" : ""} of ${formatCount(total)} records`
            : `Showing all ${formatCount(total)} records`}
        </p>
        {filtered && rows.length > 0 && (
          <button className="text-button export-matches" type="button" disabled={stale}
            onClick={() => saveTextFile(filteredCsv(result, rows), `${baseName(result.fileName)}_filtered.csv`)}>
            <Download size={15} aria-hidden="true" />Download {formatCount(rows.length)} matching {rows.length === 1 ? "row" : "rows"}
          </button>
        )}
      </div>
      {result.header.length >= 16 && rows.length > 0 && (
        <p className="table-key">Scroll across for more columns or select a row to read its values together.</p>
      )}
      <div className={result.header.length >= 16 ? "results-body wide-records" : "results-body"} key={result.analysisId}>
        <ResultsTable result={result} rows={rows} page={page} onPage={actions.setPage}
          selectedRow={selectedRow} onSelect={actions.selectRow} columns={columns} search={search} />
        {selectedRow && <ResultInspector key={selectedRow} result={result} row={selectedRow} columns={columns} />}
      </div>
      <details className="download-preview">
        <summary>Preview the downloaded file</summary>
        <p>
          The download is your file with one column added at the end, <code>prediction</code>. Every
          row and column stays as it was. Its first lines:
        </p>
        {/* Focusable, so a long line can be scrolled with the keyboard too. */}
        <pre tabIndex={0} role="region" aria-label="First lines of the downloaded file">{firstLines(result.csv, 4).join("\n")}{total > 3 ? "\n…" : ""}</pre>
      </details>
      <p className="table-key">
        Dimmed columns are in your file but not read by this model. Suspicious is the model&apos;s
        flag, not a confirmed attack.
      </p>
    </section>
  );
}

export default function AnalyzePage({ state }) {
  const { model, file, running, result, error, actions } = state;
  const { examples, loadError, retry: retryExamples } = useExamples();
  const examplesUnavailable = examples === false && !error && !result && !running;

  return (
    <div className="analyze">
      <header className="analyze-head">
        <h2 className="page-title">Analyze a CSV file</h2>
        <p className="lede">
          Each model labels records Normal or Suspicious. Original models need 3 or 9 columns.
          Upgraded models need 16 or 40. Your file stays on this computer.
        </p>
      </header>

      <div className="steps">
        <ModelStep model={model} onModel={actions.changeModel} />
        <FileStep examples={examples} retryExamples={retryExamples} file={file} running={running} upgraded={isUpgraded(model.id)}
          onUpload={actions.uploadFile} onExample={actions.loadExample} onClear={actions.clearFile} />
      </div>

      {examplesUnavailable && (
        <section className="analyze-error" role="alert">
          <h3 className="section-title">{loadError ? "Examples unavailable" : "The prediction server isn't reachable"}</h3>
          <p className="error-message">{loadError || SERVER_DOWN}</p>
        </section>
      )}
      {error && <ErrorPanel error={error} model={model}
        examples={examples} onExample={actions.loadExample} onModel={actions.changeModel}
        onRetry={error.retryable ? actions.retry : null} onClear={!file ? actions.clearFile : null} />}
      {!error && result && <Results state={state} />}
      {!error && !result && !examplesUnavailable && (
        <p className="results-empty" role="status">{running
          ? `Analyzing records with ${model.name}…`
          : "Choose a CSV to inspect records, review alerts and download predictions."}
          {running && <BusyBar />}</p>
      )}
    </div>
  );
}
