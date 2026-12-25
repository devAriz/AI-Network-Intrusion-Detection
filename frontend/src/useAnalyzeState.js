import { useEffect, useMemo, useRef, useState } from "react";
import { fetchExample, listExamples, MAX_UPLOAD_BYTES, predict } from "./api.js";
import { DEFAULT_MODEL_ID, getModel } from "./overview.js";
import { locateRow, visibleRows } from "./alerts.js";

export const RESULT_PAGE_SIZE = 25;

// The first flagged row, or row 1: the record the inspector shows first.
function firstFlagged(predictions) {
  const index = predictions.indexOf("Suspicious");
  return index >= 0 ? index + 1 : 1;
}

// Both pages can recover from an unavailable example list without reloading the tab.
export function useExamples() {
  const [examples, setExamples] = useState(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    listExamples().then((list) => {
      if (active) setExamples(list ?? false);
    });
    return () => { active = false; };
  }, [attempt]);
  function retry() {
    setExamples(null);
    setAttempt((value) => value + 1);
  }
  const failed = examples === false || examples?.ok === false;
  return { examples: failed ? false : examples, loadError: examples?.error, retry };
}

/**
 * Everything the Analyze CSV page remembers. It lives in App, so results survive a visit
 * to the Overview. The file's bytes stay in this browser tab; they are only sent to the
 * local Python server, which labels them with predict_csv.py and keeps nothing.
 *
 * Only the newest choice may change the screen. Choosing a file takes a "file ticket";
 * every prediction takes a "run ticket". A slow read or a slow answer that comes back after
 * a newer choice is simply dropped, and a prediction always uses the model selected when it
 * starts, so the results on screen always belong to the file and model they name.
 */
export default function useAnalyzeState() {
  const [modelId, setModelId] = useState(DEFAULT_MODEL_ID);
  const [file, setFile] = useState(null); // { name, size, bytes, key } or { name, pending: true }
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState(null); // the last successful analysis
  const [error, setError] = useState(null); // { message, fileName, modelName, serverDown }
  const [change, setChange] = useState(null); // what a model switch changed on the same file
  const [preferredRow, selectRow] = useState(1);
  const [suspiciousOnly, setFilter] = useState(false);
  const [search, setSearch] = useState("");
  const rows = useMemo(() => result ? visibleRows(result, suspiciousOnly, search) : [],
    [result, suspiciousOnly, search]);
  const { selectedRow, page } = locateRow(rows, preferredRow, RESULT_PAGE_SIZE);

  const fileTicket = useRef(0);
  const runTicket = useRef(0);
  const currentModel = useRef(DEFAULT_MODEL_ID);
  const currentFile = useRef(null); // the file whose bytes are ready, if any

  // columns: the file's header names as the server read them, when it got that far.
  function fail(message, fileName, { serverDown = false, columns, status, example } = {}) {
    const modelId = currentModel.current;
    const retryable = serverDown || status >= 500 || status === 408 || Boolean(example);
    setRunning(false);
    setResult(null);
    setChange(null);
    setError({ message, fileName, modelId, modelName: getModel(modelId).name, serverDown, columns, retryable, example });
  }

  async function run(readyFile) {
    const ticket = ++runTicket.current;
    const runModelId = currentModel.current; // the model selected right now
    setRunning(true);
    const answer = await predict(readyFile.bytes, runModelId);
    if (ticket !== runTicket.current) return; // a newer file or model was chosen meanwhile
    if (!answer.ok) {
      fail(answer.error, readyFile.name, answer);
      return;
    }
    const sameFile = result && result.fileKey === readyFile.key;
    if (sameFile && result.model.id !== answer.model.id) {
      const rows = [];
      answer.predictions.forEach((after, index) => {
        if (after !== result.predictions[index]) rows.push({ row: index + 1, to: after });
      });
      setChange({ fromName: result.model.name, toName: answer.model.name, rows, total: answer.predictions.length });
    } else {
      setChange(null);
    }
    if (!sameFile) {
      selectRow(firstFlagged(answer.predictions));
      clearFilters();
    }
    setResult({ ...answer, fileName: readyFile.name, fileKey: readyFile.key, analysisId: ticket });
    setError(null);
    setRunning(false);
  }

  // A new file was chosen: from now on, only this file's read and prediction count.
  function beginFile(name) {
    const ticket = ++fileTicket.current;
    runTicket.current += 1; // drop any prediction still on its way for an older file
    currentFile.current = null;
    setFile({ name, pending: true });
    setError(null); // an earlier file's problem no longer applies
    setRunning(true);
    return ticket;
  }

  async function takeBytes(ticket, name, bytes) {
    if (ticket !== fileTicket.current) return; // a newer file was chosen while this one loaded
    const ready = { name, size: bytes.byteLength, bytes, key: `${ticket}:${name}` };
    currentFile.current = ready;
    setFile(ready);
    await run(ready);
  }

  async function uploadFile(browserFile) {
    if (!browserFile) return;
    const ticket = beginFile(browserFile.name);
    // Check the size before reading, so a huge file never fills the browser's memory.
    if (browserFile.size > MAX_UPLOAD_BYTES) {
      setFile({ name: browserFile.name, size: browserFile.size });
      fail("the file is larger than 20 MB, the limit for this page.", browserFile.name);
      return;
    }
    let bytes;
    try {
      bytes = await browserFile.arrayBuffer();
    } catch {
      if (ticket === fileTicket.current) {
        setFile(null);
        fail("the browser couldn't read this file. Choose it again, or copy it to another folder first.", browserFile.name);
      }
      return;
    }
    await takeBytes(ticket, browserFile.name, bytes);
  }

  function selectModel(nextId) {
    currentModel.current = nextId;
    setModelId(nextId);
  }

  async function loadExample(example, nextModelId) {
    const name = example.file.split("/").pop();
    const ticket = beginFile(name);
    // The shortcut changes both choices at once. Never rerun the previous
    // upload just because the example needs a different model.
    if (nextModelId) selectModel(nextModelId);
    const answer = await fetchExample(example.id);
    if (ticket !== fileTicket.current) return;
    if (!answer.ok) {
      setFile(null);
      fail(answer.error, name, { ...answer, example });
      return;
    }
    await takeBytes(ticket, name, answer.bytes);
  }

  async function changeModel(nextId) {
    selectModel(nextId);
    if (currentFile.current) {
      setError(null); // the old error was about the previous model
      await run(currentFile.current); // re-run the same file with the new model
    } else {
      // A file is still loading: it will run with this model when it is ready.
      runTicket.current += 1;
    }
  }

  function clearFilters() {
    setFilter(false);
    setSearch("");
  }

  function setPage(next) {
    const first = rows[next * RESULT_PAGE_SIZE];
    if (first) selectRow(first);
  }

  function clearFile() {
    // A read or prediction that finishes later must not restore discarded data.
    fileTicket.current += 1;
    runTicket.current += 1;
    currentFile.current = null;
    setFile(null);
    setResult(null);
    setError(null);
    setChange(null);
    setRunning(false);
    selectRow(1);
    clearFilters();
  }

  function retry() {
    if (error?.example) return loadExample(error.example);
    if (!currentFile.current) return;
    setError(null);
    return run(currentFile.current);
  }

  // The results on screen match what is selected: same file, same model, nothing running.
  const current = Boolean(result && !running && file && file.key === result.fileKey && result.model.id === modelId);

  return {
    model: getModel(modelId), file, running, result, current, error, change,
    rows, selectedRow, suspiciousOnly, search, page,
    actions: { uploadFile, loadExample, changeModel, setFilter, setSearch, clearFilters, selectRow, setPage, clearFile, retry },
  };
}
