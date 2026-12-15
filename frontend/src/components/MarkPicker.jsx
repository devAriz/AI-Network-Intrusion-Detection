import { useLayoutEffect, useRef } from "react";

/**
 * A small list that opens where several marks share one spot, so each record can still be
 * chosen. Focus moves into the list; Escape or clicking elsewhere closes it.
 * picker: { x, y, rows } in pixels inside the chart; bounds: the chart's { width, height }.
 */
export default function MarkPicker({ picker, file, predictions, bounds, onPick, onClose }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    ref.current?.querySelector("button")?.focus({ preventScroll: true });
  }, [picker]);
  return (
    <div ref={ref}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          event.preventDefault();
          onClose(true);
        }
      }}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) onClose(false);
      }}
      className="picker"
      role="dialog"
      aria-label={`${picker.rows.length} records at this spot`}
      style={{
        left: Math.max(4, Math.min(picker.x + 12, bounds.width - 260)),
        top: Math.max(4, Math.min(picker.y + 12, bounds.height - 230)),
      }}
    >
      <p className="picker-title">{picker.rows.length} records at this spot</p>
      <ul>
        {picker.rows.map((row) => {
          const record = file.records[row - 1];
          const label = predictions[row - 1];
          return (
            <li key={row}>
              <button type="button" onClick={() => onPick(row)}>
                <span className={`shape-icon is-${label.toLowerCase()}`} aria-hidden="true" />
                Row {row}
                {record.id ? `, ${record.id}` : ""}: {label}
              </button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
