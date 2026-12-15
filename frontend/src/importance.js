// Feature importance as the training script saved it (top_inputs in evaluation.json): how
// much each input helped the model separate Normal from Suspicious across the training
// data. It is global: it describes the model, never the reason for one prediction.
import { COLUMN_LABELS } from "./overview.js";

// The 9-input models turn each text category into yes/no columns named like "service_http".
const CATEGORY = /^(protocol_type|service|flag)_(.+)$/;

export function inputLabel(name) {
  if (Object.hasOwn(COLUMN_LABELS, name)) return COLUMN_LABELS[name];
  const match = CATEGORY.exec(name);
  return match ? `${COLUMN_LABELS[match[1]]} = ${match[2]}` : name;
}

// The saved inputs, largest first, and what the inputs not listed add up to. Shares are
// rounded to 4 decimals when saved, so "the rest" is approximate and never below 0.
export function importanceRows(topInputs) {
  const rows = [...topInputs]
    .sort((a, b) => b.importance - a.importance)
    .map(({ input, importance }) => ({ input, label: inputLabel(input), share: importance }));
  const listed = rows.reduce((sum, r) => sum + r.share, 0);
  return { rows, rest: Math.max(0, Math.round((1 - listed) * 10000) / 10000) };
}
