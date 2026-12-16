import { useState } from "react";
import {
  canRead, DEFAULT_DATASET_ID, DEFAULT_MODEL_ID, firstFlaggedRow, getFile, getModel, getResult, MODELS,
} from "./overview.js";
import { PAGE_SIZE } from "./components/RecordExplorer.jsx";

// Which rows the table lists: all of them, or only the Suspicious ones.
function visibleRowsFor(file, result, suspiciousOnly) {
  const rows = file.records.map((record) => record.row);
  if (!suspiciousOnly || !result.ok) return rows;
  return rows.filter((row) => result.predictions[row - 1] === "Suspicious");
}

// The table page that holds `row`, or the nearest valid page if the row is filtered out.
function pageFor(visibleRows, row, currentPage) {
  const index = visibleRows.indexOf(row);
  if (index >= 0) return Math.floor(index / PAGE_SIZE);
  const lastPage = Math.max(0, Math.ceil(visibleRows.length / PAGE_SIZE) - 1);
  return Math.min(currentPage, lastPage);
}

/**
 * Everything the Overview remembers. It lives in App, so it survives a visit to another view.
 * - The dataset and the model are separate choices. A model switch keeps the file, the
 *   selected record and the filter; a dataset switch starts again from the first flagged row.
 * - A model that can't read the file keeps both choices and explains why (see Incompatible).
 */
export default function useOverviewState() {
  const [datasetId, setDatasetId] = useState(DEFAULT_DATASET_ID);
  const [modelId, setModelId] = useState(DEFAULT_MODEL_ID);
  const [selectedRow, setSelectedRow] = useState(() => firstFlaggedRow(DEFAULT_DATASET_ID, DEFAULT_MODEL_ID));
  const [suspiciousOnly, setSuspiciousOnly] = useState(false);
  const [page, setPage] = useState(() => Math.floor((firstFlaggedRow(DEFAULT_DATASET_ID, DEFAULT_MODEL_ID) - 1) / PAGE_SIZE));
  const [change, setChange] = useState(null);
  const [lastReader, setLastReader] = useState({}); // dataset → last model that could read it
  // How the field is drawn: the 3-D cube or the flat 2-D chart (same records, same labels).
  const [fieldMode, setFieldMode] = useState("cube");

  const file = getFile(datasetId);
  const model = getModel(modelId);
  const result = getResult(datasetId, modelId);
  const visibleRows = visibleRowsFor(file, result, suspiciousOnly);

  function selectRow(row) {
    setSelectedRow(row);
    const index = visibleRows.indexOf(row);
    if (index >= 0) setPage(Math.floor(index / PAGE_SIZE));
  }

  function changeModel(nextId) {
    if (nextId === modelId) return;
    const next = getResult(datasetId, nextId);
    if (result.ok && next.ok) {
      const rows = [];
      result.predictions.forEach((before, index) => {
        const after = next.predictions[index];
        if (before !== after) rows.push({ row: index + 1, id: file.records[index].id, to: after });
      });
      setChange({ token: Date.now(), toName: getModel(nextId).name, rows });
    } else {
      setChange(null);
    }
    if (next.ok) setLastReader((known) => ({ ...known, [datasetId]: nextId }));
    setModelId(nextId);
    setPage((current) => pageFor(visibleRowsFor(file, next, suspiciousOnly), selectedRow, current));
  }

  // A shortcut may select a file and its model together. If the file is
  // already open, preserve the selected record and compare the two models.
  function changeDataset(nextId, nextModelId = modelId) {
    if (nextId === datasetId) return changeModel(nextModelId);
    const readable = canRead(nextId, nextModelId);
    const row = readable ? firstFlaggedRow(nextId, nextModelId) : 1;
    if (readable) setLastReader((known) => ({ ...known, [nextId]: nextModelId }));
    setDatasetId(nextId);
    setModelId(nextModelId);
    setSelectedRow(row);
    setSuspiciousOnly(false);
    setPage(Math.floor((row - 1) / PAGE_SIZE));
    setChange(null);
  }

  function setFilter(on) {
    setSuspiciousOnly(on);
    setPage((current) => pageFor(visibleRowsFor(file, result, on), selectedRow, on ? 0 : current));
  }

  // For an incompatible choice: the last model that could read this file, else the default.
  const fallbackId = lastReader[datasetId] ??
    (canRead(datasetId, DEFAULT_MODEL_ID) ? DEFAULT_MODEL_ID : MODELS.find((m) => canRead(datasetId, m.id)).id);

  return {
    file, model, result, visibleRows, selectedRow, suspiciousOnly, page, change, fieldMode,
    fallback: getModel(fallbackId),
    hiddenByFilter: result.ok && !visibleRows.includes(selectedRow),
    actions: { selectRow, changeModel, changeDataset, setFilter, setPage, setFieldMode },
  };
}
