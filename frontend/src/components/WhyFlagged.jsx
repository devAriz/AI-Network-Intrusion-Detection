import { useEffect, useState } from "react";
import { fetchExplanation } from "../api.js";
import { sentence } from "../explainError.js";
import { formatCount } from "../overview.js";

export const EXPLAINED_MODEL = "dt_3"; // the same id as MODEL_ID in explain_tree.py

// The selected alert's real path through the saved decision tree, read by explain_tree.py.
// `values` holds the row's inputs in the model's order, as text from the file.
export default function WhyFlagged({ modelId, inputs, values }) {
  const [answer, setAnswer] = useState(null);
  const explained = modelId === EXPLAINED_MODEL;
  const header = inputs.join(",");
  const line = values.join(",");

  useEffect(() => {
    if (!explained) return undefined;
    let current = true; // becomes false when another row is selected before the reply arrives
    setAnswer(null);
    fetchExplanation(`${header}\n${line}\n`, modelId).then((reply) => {
      if (current) setAnswer(reply);
    });
    return () => { current = false; };
  }, [explained, header, line, modelId]);

  let body;
  if (!explained) {
    body = (
      <p className="why-note">
        This explanation is available only for the single decision tree with 3 features, the
        default model.
      </p>
    );
  } else if (!answer) {
    body = <p className="why-note" role="status">Reading the tree…</p>;
  } else if (!answer.ok) {
    body = <p className="why-note" role="status">No explanation: {sentence(answer.error)}</p>;
  } else {
    body = (
      <>
        <ol className="why-steps">
          {answer.steps.map((step) => <li key={step}>{sentence(step)}</li>)}
        </ol>
        <p className="why-leaf">
          The path ends at a leaf labelled <strong>{answer.label}</strong>. Of
          the {formatCount(answer.training_total)} training records that ended
          there, {formatCount(answer.training_counts.Suspicious)} were Suspicious
          and {formatCount(answer.training_counts.Normal)} were Normal.
        </p>
        <p className="why-note">This explains the model&apos;s rule. It does not prove an attack.</p>
      </>
    );
  }
  return (
    <section className="why-flagged" aria-labelledby="why-title">
      <h5 id="why-title" className="values-heading">Why was this flagged?</h5>
      {body}
    </section>
  );
}
