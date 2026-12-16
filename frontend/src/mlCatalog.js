// Each Overview dataset uses saved predictions. The expanded sample has all
// six models. Only the local prediction server runs them on a visitor's CSV.
import overview from "./data/overview.json" with { type: "json" };
import upgrade from "./data/ml.json" with { type: "json" };

export const UPGRADED = upgrade.models;
export const EXPANDED_SAMPLE = upgrade.expanded;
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
