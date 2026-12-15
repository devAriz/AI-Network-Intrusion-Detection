import { useState } from "react";
import { DEFAULT_MODEL_ID } from "./overview.js";
import { findType } from "./attacks.js";

/**
 * What the Attack Statistics page remembers: the model and the selected attack type. It
 * lives in App, so both survive a visit to another page. It starts on the original Stage 3
 * tree and the largest attack type in the test set.
 */
export default function useAttackState() {
  const [modelId, setModelId] = useState(DEFAULT_MODEL_ID);
  const [selected, setSelected] = useState(() => findType(null).attack_type);
  return { modelId, selected, actions: { setModelId, setSelected } };
}
