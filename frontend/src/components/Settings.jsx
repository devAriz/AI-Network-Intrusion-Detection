import { ChevronDown } from "lucide-react";
import { canRead, DATASETS, DEFAULT_MODEL_ID, getDatasetInfo, MODELS, shortModelName } from "../overview.js";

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
        <p className="setting-note">
          <span className={`origin is-${file.kind}`}>{info.origin}</span>
          <span aria-hidden="true"> · </span><strong>{file.fileName}</strong>
          <span className="setting-description"> · {info.description}</span>
        </p>
      </div>
      <div className="setting">
        <label className="setting-label" htmlFor="model-select">Model</label>
        <Select
          id="model-select"
          value={model.id}
          onChange={onModel}
          options={MODELS.map((m) => [
            m.id,
            canRead(file.id, m.id) ? shortModelName(m) : `${shortModelName(m)} (not for this file)`,
          ])}
        />
        <p className="setting-note">
          {model.id === DEFAULT_MODEL_ID && "The original Stage 3 model, used by default. "}
          <span className="setting-inputs">Reads {model.inputs.length} inputs. </span>
          <button type="button" className="text-button" onClick={onShowScores}>
            Test scores
          </button>
        </p>
      </div>
    </section>
  );
}
