import { useState } from "react";
import { DEFAULT_MODEL_ID } from "./overview.js";
import { findType } from "./attacks.js";

/**
 * What the Attack Statistics page remembers. It lives in App, so all of it survives a visit
 * to another page:
 * - source: which data "Predictions in your data" describes. It prefers the current Analyze
 *   CSV results and falls back to the Overview's example when there are none.
 * - modelId and selected: the model and attack type of the labelled test-set section. It
 *   starts on the original Stage 3 tree and the largest attack type in the test set.
 */
export default function useAttackState() {
  const [source, setSource] = useState("analysis");
  const [modelId, setModelId] = useState(DEFAULT_MODEL_ID);
  const [selected, setSelected] = useState(() => findType(null).attack_type);
  return { source, modelId, selected, actions: { setSource, setModelId, setSelected } };
}
