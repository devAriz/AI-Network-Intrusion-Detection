import { formatCount, formatScore, getModel, DEFAULT_MODEL_ID, HELDOUT_SET } from "../overview.js";
import { isUpgraded } from "../mlCatalog.js";

// The selected model's saved results on the held-out test set.
// They describe the model, not the file above, so they sit apart from the breakdown.
export default function TestScores({ model }) {
  const r = model.heldout;
  const flagged = r.true_positives + r.false_positives;
  const attacks = r.true_positives + r.false_negatives;
  const normal = r.true_negatives + r.false_positives;
  const reference = getModel(DEFAULT_MODEL_ID);
  const validationWinnerDidWorse =
    model.chosen_by_validation && model.id !== reference.id && r.f1 < reference.heldout.f1;

  const ratios = [
    { id: "precision", name: "Precision", value: r.precision,
      text: `${formatCount(r.true_positives)} of the ${formatCount(flagged)} records it flagged were real attacks.` },
    { id: "recall", name: "Recall", value: r.recall,
      text: `It caught ${formatCount(r.true_positives)} of the ${formatCount(attacks)} attacks.` },
    { id: "f1", name: "F1 score", value: r.f1,
      text: "Precision and recall in one score. 1.00 would be perfect." },
  ];

  return (
    <section className="scores" id="test-scores" aria-labelledby="scores-title" tabIndex={-1}>
      <div className="scores-head">
        <h2 id="scores-title" className="section-title">How this model scored on test data</h2>
        <p>
          {model.name}, measured once on {formatCount(HELDOUT_SET.records)} labeled NSL-KDD
          records it never saw in training. These scores cover the full test set.
          {isUpgraded(model.id) && (
            <> Accuracy was {(100 * r.accuracy).toFixed(1)}%.
              {model.recommended && " We chose this model using checks within the training data."}</>
          )}
        </p>
      </div>
      <div className="score-grid">
        {ratios.map((ratio) => (
          <div key={ratio.id} className="score">
            <p className="score-name" id={`score-${ratio.id}`}>{ratio.name}</p>
            <p className="score-value">{formatScore(ratio.value)}</p>
            <div className="meter" role="meter" aria-labelledby={`score-${ratio.id}`}
              aria-valuemin={0} aria-valuemax={1} aria-valuenow={Number(ratio.value.toFixed(3))}>
              <span style={{ width: `${ratio.value * 100}%` }} />
            </div>
            <p className="score-note">{ratio.text}</p>
          </div>
        ))}
        <div className="score">
          <p className="score-name">False alarms</p>
          <p className="score-value">{formatCount(r.false_positives)}</p>
          <p className="score-note">
            of {formatCount(normal)} normal records were flagged Suspicious.
          </p>
        </div>
        <div className="score">
          <p className="score-name">Missed attacks</p>
          <p className="score-value">{formatCount(r.false_negatives)}</p>
          <p className="score-note">of {formatCount(attacks)} attacks were labelled Normal.</p>
        </div>
      </div>
      {validationWinnerDidWorse && (
        <p className="note">
          This model scored best in cross-validation, a test on parts of the training data (F1{" "}
          {formatScore(model.validation_f1)}). On the held-out records its F1 is lower than the
          original tree&apos;s ({formatScore(reference.heldout.f1)}).
        </p>
      )}
    </section>
  );
}
