// The two upgraded models, before their final test. ml_models.json is written by
// export_ml_catalog.py from the frozen manifest and holds no test or validation scores,
// so the dashboard can't show any. Only the local prediction server runs these models,
// on a file the visitor chooses. The Overview keeps the original four models only.
import overview from "./data/overview.json" with { type: "json" };
import upgrade from "./data/ml_models.json" with { type: "json" };

export const UPGRADED = upgrade.models;
export const ML_EXAMPLE = upgrade.example;          // training records only
export const FINAL_TEST_NOTE = upgrade.note;        // "Final test pending. …"
export const ANALYSIS_MODELS = [...overview.models, ...UPGRADED];
export const RECOMMENDED_MODEL = UPGRADED.find((model) => model.recommended);
export const isUpgraded = (id) => UPGRADED.some((model) => model.id === id);

// Keep the labels and accepted values tied to the Python schema that produced
// the templates. A common field can have different limits in the original CLI.
export const UPGRADED_LABELS = Object.fromEntries(
  Object.entries(upgrade.reference).map(([name, [label]]) => [name, label]),
);
export const UPGRADED_HELP = Object.fromEntries(
  Object.entries(upgrade.reference).map(([name, [, meaning, format]]) => [name, [meaning, format]]),
);
