import { useRef, useState } from "react";
import { ChevronRight, CornerDownLeft } from "lucide-react";
import { LANES } from "../architecture.js";

/**
 * How the parts of the system connect, as two lanes of boxes joined by arrows. Selecting a
 * box (click, Enter, or the arrow keys inside a lane) shows what it does, its real files
 * and what it never does. Each lane is a toolbar: Tab enters it, arrows move within it.
 */
export default function ArchitectureDiagram() {
  const [selected, setSelected] = useState("server");
  const laneRefs = useRef({});
  const lane = LANES.find((l) => l.parts.some((p) => p.id === selected));
  const part = lane.parts.find((p) => p.id === selected);

  function onKeyDown(event, laneId, index) {
    const parts = LANES.find((l) => l.id === laneId).parts;
    const moves = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
    let next = null;
    if (event.key in moves) next = Math.min(parts.length - 1, Math.max(0, index + moves[event.key]));
    if (event.key === "Home") next = 0;
    if (event.key === "End") next = parts.length - 1;
    if (next === null) return;
    event.preventDefault();
    setSelected(parts[next].id);
    laneRefs.current[laneId]?.querySelectorAll("button")[next]?.focus();
  }

  return (
    <section className="panel architecture" aria-labelledby="architecture-title">
      <h3 className="section-title" id="architecture-title">How the system fits together</h3>
      <p>Select a part to see what it does and which files do it. Arrow keys move along a row.</p>
      {LANES.map((l) => (
        <div key={l.id} className={`lane is-${l.id}`}>
          <p className="lane-title"><strong>{l.title}.</strong> {l.note}</p>
          <div className="lane-parts" role="toolbar" aria-label={l.title} ref={(el) => { laneRefs.current[l.id] = el; }}>
            {l.parts.map((p, i) => {
              const on = p.id === selected;
              // One tab stop per lane: the selected part, or the first part of the other lane.
              const tabbable = on || (lane.id !== l.id && i === 0);
              return (
                <div key={p.id} className="part-slot">
                  {i > 0 && <ChevronRight className="flow-arrow" size={20} aria-hidden="true" />}
                  <button type="button" className={on ? "part is-on" : "part"} aria-pressed={on}
                    aria-controls="architecture-detail" tabIndex={tabbable ? 0 : -1}
                    onClick={() => setSelected(p.id)} onKeyDown={(event) => onKeyDown(event, l.id, i)}>
                    <span className="part-step" aria-hidden="true">{i + 1}</span>
                    <strong>{p.name}</strong>
                    <span className="part-short">{p.short}</span>
                  </button>
                </div>
              );
            })}
          </div>
          <p className="lane-return"><CornerDownLeft size={16} aria-hidden="true" /> {l.returns}</p>
        </div>
      ))}
      <div className="part-detail" id="architecture-detail" aria-live="polite">
        <h4>{part.name} <span>· {lane.title.toLowerCase()}</span></h4>
        <p>{part.does}</p>
        <p className="part-files"><span>Files:</span> {part.files.map((f) => <code key={f}>{f}</code>)}</p>
        <p className="part-never">{part.never}</p>
      </div>
    </section>
  );
}
