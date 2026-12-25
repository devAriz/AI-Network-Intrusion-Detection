// The frozen catalog supplies templates and column help. ml_export.py publishes
// aggregate scores separately. Only the local prediction server runs a model.
import overview from "./data/overview.json" with { type: "json" };
import upgrade from "./data/ml_models.json" with { type: "json" };
import results from "./data/ml.json" with { type: "json" };

export const UPGRADED = upgrade.models;
export const ML_EXAMPLE = upgrade.example;          // training records only
export const ML_RESULTS = results;
export const ANALYSIS_MODELS = [...overview.models, ...UPGRADED];
export const RECOMMENDED_MODEL = UPGRADED.find((model) => model.recommended);
export const isUpgraded = (id) => UPGRADED.some((model) => model.id === id);

const percent = (value) => `${(100 * value).toFixed(2)}%`;

// Only the recommended upgrade was evaluated on the clean test.
export function upgradeSummary(id) {
  const clean = Object.hasOwn(ML_RESULTS.independent.metrics, id);
  const cohort = clean ? ML_RESULTS.independent : ML_RESULTS.comparison;
  const metrics = cohort.metrics[id];
  const source = clean
    ? "On the KDDTest+ clean test"
    : "Not evaluated on KDDTest+. In the retrospective KDDTrain+ comparison";
  return `${source} (${cohort.rows.toLocaleString("en-US")} records), `
    + `recall was ${percent(metrics.recall)} and accuracy was ${percent(metrics.accuracy)}. `
    + `There were ${metrics.fp.toLocaleString("en-US")} false alarms among `
    + `${cohort.normal.toLocaleString("en-US")} normal records (${percent(metrics.fpr)}).`;
}

// Keep the labels and accepted values tied to the Python schema that produced
// the templates. A common field can have different limits in the original CLI.
export const UPGRADED_LABELS = Object.fromEntries(
  Object.entries(upgrade.reference).map(([name, [label]]) => [name, label]),
);
export const UPGRADED_HELP = Object.fromEntries(
  Object.entries(upgrade.reference).map(([name, [, meaning, format]]) => [name, [meaning, format]]),
);
