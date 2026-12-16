import { canRead, listInWords } from "../overview.js";
import { isUpgraded } from "../mlCatalog.js";

// Shown instead of the field when the chosen model can't read the chosen file.
export default function Incompatible({ file, model, result, fallback, onDataset, onModel }) {
  const have = model.inputs.filter((name) => file.columns.includes(name));
  const otherDemo = file.id === "demo_3" && canRead("demo_9", model.id);
  const upgraded = isUpgraded(model.id);

  function recover(action, choice, control) {
    // The recovery buttons disappear immediately after either choice.
    document.getElementById(control)?.focus();
    action(choice);
  }

  return (
    <section className="incompatible" aria-labelledby="incompatible-title">
      <h2 id="incompatible-title" className="section-title">
        This model can&apos;t read this file
      </h2>
      {upgraded ? (
        <>
          <p className="incompatible-text">
            {file.fileName} has {have.length} of the {model.inputs.length} columns this model needs.
            Open the expanded sample to keep this model, or choose a compatible model to keep this file.
          </p>
          <details className="missing-inputs" key={file.id}>
            <summary>Show {result.missing.length} missing columns</summary>
            <ul>{result.missing.map((name) => <li key={name}><code>{name}</code></li>)}</ul>
          </details>
        </>
      ) : (
        <>
          <p className="incompatible-text">
            {model.name} needs {model.inputs.length} input columns. {file.fileName} has{" "}
            {have.length === 0 ? "none of them" : `only ${have.length}: ${listInWords(have)}`}. It is
            missing {listInWords(result.missing)}.
          </p>
          <p className="cli-quote">
            predict_csv.py gives the same answer: “{result.reason}”
          </p>
        </>
      )}
      <div className="incompatible-actions">
        {upgraded && (
          <button type="button" className="button button-primary"
            onClick={() => recover(onDataset, "expanded", "dataset-select")}>
            Use the expanded sample
          </button>
        )}
        {otherDemo && (
          <button type="button" className="button button-primary" onClick={() => onDataset("demo_9")}>
            Use the 9-column demo
          </button>
        )}
        {file.id !== "sample" && canRead("sample", model.id) && (
          <button type="button" className="button button-outline" onClick={() => onDataset("sample")}>
            Load the held-out sample
          </button>
        )}
        <button type="button" className="button button-outline" onClick={() => recover(onModel, fallback.id, "model-select")}>
          Use {fallback.name}
        </button>
      </div>
    </section>
  );
}
