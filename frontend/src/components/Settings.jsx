import { ChevronDown } from "lucide-react";
import { canRead, DATASETS, DEFAULT_MODEL_ID, getDatasetInfo, overviewModels, shortModelName } from "../overview.js";
import { isUpgraded, RECOMMENDED_MODEL } from "../mlCatalog.js";

function Select({ id, value, onChange, options }) {
  return (
    <div className="select-wrap">
      <select id={id} value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map(([optionValue, text]) => (
          <option key={optionValue} value={optionValue}>{text}</option>
        ))}
      </select>
      <ChevronDown size={18} aria-hidden="true" />
    </div>
  );
}

// What the visitor is looking at: one file and one model, readable at a glance.
export default function Settings({ file, model, onDataset, onModel, onShowScores }) {
  const info = getDatasetInfo(file.id);
  const available = overviewModels(file.id);
  // Keep an incompatible selection visible so the menu and explanation agree.
  const models = available.some((m) => m.id === model.id) ? available : [...available, model];
  const recommendedActive = file.id === "expanded" && model.recommended;
  return (
    <section className="settings" aria-label="Dataset and model">
      <div className="setting">
        <label className="setting-label" htmlFor="dataset-select">Dataset</label>
        <Select
          id="dataset-select"
          value={file.id}
          onChange={onDataset}
          options={DATASETS.map((dataset) => [dataset.id, dataset.name])}
        />
        <p className="setting-note dataset-note">
          <span>
            <span className={`origin is-${file.kind}`}>{info.origin}</span>
            <span aria-hidden="true"> · </span><strong>{file.fileName}</strong>
            <span className="setting-description"> · {info.description}</span>
          </span>
          <button type="button" className="text-button try-recommended" aria-disabled={Boolean(recommendedActive)}
            title={`Open the expanded sample with ${RECOMMENDED_MODEL.name}`}
            onClick={() => onDataset("expanded", RECOMMENDED_MODEL.id)}>
            {recommendedActive ? "Recommended model active" : "Try recommended model"}
          </button>
        </p>
      </div>
      <div className="setting">
        <label className="setting-label" htmlFor="model-select">Model</label>
        <Select
          id="model-select"
          value={model.id}
          onChange={onModel}
          options={models.map((m) => [
            m.id,
            canRead(file.id, m.id) ? shortModelName(m) : `${shortModelName(m)} (not for this file)`,
          ])}
        />
        <p className="setting-note" aria-live="polite">
          {model.id === DEFAULT_MODEL_ID && "The original Stage 3 model, used by default. "}
          {isUpgraded(model.id) && (canRead(file.id, model.id)
            ? `Flags scores of ${model.threshold} or higher. `
            : "This model needs the expanded sample. ")}
          <span className="setting-inputs">Reads {model.inputs.length} inputs. </span>
          <button type="button" className="text-button" onClick={onShowScores}>
            Test scores
          </button>
        </p>
      </div>
    </section>
  );
}
