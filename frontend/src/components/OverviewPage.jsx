import { useState } from "react";
import Settings from "./Settings.jsx";
import PredictionField from "./PredictionField.jsx";
import Breakdown, { ChangeNote } from "./Breakdown.jsx";
import Inspector from "./Inspector.jsx";
import Incompatible from "./Incompatible.jsx";
import RecordExplorer from "./RecordExplorer.jsx";
import TestScores from "./TestScores.jsx";
import PredictionCube from "./PredictionCube.jsx";
import FallbackBoundary from "./FallbackBoundary.jsx";
import { ArrowRight, Box, ChartScatter, Grid2x2 } from "lucide-react";

export default function OverviewPage({ state }) {
  const { file, model, result, visibleRows, selectedRow, suspiciousOnly, page, change, fallback,
    hiddenByFilter, fieldMode, actions } = state;
  const [cubeFailedFor, setCubeFailedFor] = useState(null); // the dataset whose 3-D view failed
  const cube = fieldMode === "cube";
  const flat = result.ok && (
    <PredictionField key={file.id} file={file} result={result} selectedRow={selectedRow}
      onSelect={actions.selectRow} change={change} />
  );

  function showScores() {
    const scores = document.getElementById("test-scores");
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    scores?.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
    scores?.focus({ preventScroll: true });
  }

  return (
    <div className="overview">
      <div className="intro">
        <div>
          <h2 className="page-title">Traffic overview</h2>
          <p className="lede overview-lede">See which recorded connections the model flags for review. Switch models to compare predictions.</p>
        </div>
        <a className="button button-primary" href="#/analyze">Analyze your CSV <ArrowRight size={18} aria-hidden="true" /></a>
      </div>
      <Settings
        file={file}
        model={model}
        onDataset={actions.changeDataset}
        onModel={actions.changeModel}
        onShowScores={showScores}
      />

      {result.ok ? (
        <div className="workbench">
          <div className="area-field">
            <div className="field-heading">
              <h3 className="section-title"><ChartScatter aria-hidden="true" size={20} /> Prediction field</h3>
              <span className="field-count">{file.total} records</span>
              <div className="segmented field-mode" role="group" aria-label="How to draw the field">
                <button type="button" aria-pressed={cube} onClick={() => actions.setFieldMode("cube")}>
                  <Box size={16} aria-hidden="true" /> 3-D
                </button>
                <button type="button" aria-pressed={!cube} onClick={() => actions.setFieldMode("flat")}>
                  <Grid2x2 size={16} aria-hidden="true" /> Flat
                </button>
              </div>
            </div>
            {/* Keyed by file: a new dataset starts a fresh field (and closes any open picker),
                while a model switch keeps it, so changed marks can animate in place. */}
            {cube ? (
              <FallbackBoundary resetKey={file.id} fallback={flat}
                onFail={() => setCubeFailedFor(file.id)}>
                <PredictionCube key={file.id} file={file} result={result} selectedRow={selectedRow}
                  onSelect={actions.selectRow} change={change} />
              </FallbackBoundary>
            ) : flat}
            {cube && cubeFailedFor === file.id && (
              <p className="hidden-note" role="status">The 3-D view couldn&apos;t be drawn in this browser, so the flat view is shown.</p>
            )}
            <ChangeNote change={change} total={file.total} />
          </div>
          <div className="area-counts">
            <Breakdown file={file} result={result} />
          </div>
          <div className="area-inspector">
            <Inspector
              file={file}
              result={result}
              model={model}
              selectedRow={selectedRow}
              hiddenByFilter={hiddenByFilter}
              onShowAll={() => actions.setFilter(false)}
            />
          </div>
        </div>
      ) : (
        <Incompatible
          file={file}
          model={model}
          result={result}
          fallback={fallback}
          onDataset={actions.changeDataset}
          onModel={actions.changeModel}
        />
      )}

      <RecordExplorer
        file={file}
        result={result}
        model={model}
        visibleRows={visibleRows}
        selectedRow={selectedRow}
        onSelect={actions.selectRow}
        suspiciousOnly={suspiciousOnly}
        onFilter={actions.setFilter}
        page={page}
        onPage={actions.setPage}
      />

      <TestScores model={model} />
    </div>
  );
}
