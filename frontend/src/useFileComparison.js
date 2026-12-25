import { useRef, useState } from "react";
import { predict } from "./api.js";
import { analysisReady, comparisonModels } from "./stats.js";

/**
 * Runs the other models on the file the Analyze CSV page last analyzed, so Attack
 * Statistics can compare them on the same records. Python (predict_csv.py through the
 * local server) gives every label; nothing is reused from a different file.
 *
 * The answers belong to one analysis. When a new file or model is analyzed, or the file is
 * cleared, the old answers are no longer shown and any request still on its way is ignored.
 * Only the labels and counts are kept, not the CSV text, to keep memory use small.
 */
export default function useFileComparison(analyze) {
  const [state, setState] = useState({ key: null, answers: {}, running: false });
  const latestKey = useRef(null);
  const key = analysisReady(analyze) ? analyze.result.analysisId : null;
  latestKey.current = key;

  async function compare() {
    if (!analysisReady(analyze)) return;
    const { result, file } = analyze;
    const runKey = result.analysisId;
    setState({ key: runKey, answers: {}, running: true });
    for (const model of comparisonModels(result)) {
      if (model.id === result.model.id) continue;
      const answer = await predict(file.bytes, model.id);
      if (latestKey.current !== runKey) return; // the analysis changed meanwhile: drop it
      const kept = answer.ok
        ? { ok: true, predictions: answer.predictions }
        : { ok: false, error: answer.error, serverDown: Boolean(answer.serverDown) };
      setState((now) => (now.key === runKey ? { ...now, answers: { ...now.answers, [model.id]: kept } } : now));
    }
    setState((now) => (now.key === runKey ? { ...now, running: false } : now));
  }

  const fresh = key !== null && state.key === key;
  return {
    answers: fresh ? state.answers : {},
    running: fresh && state.running,
    asked: fresh,
    compare,
  };
}
