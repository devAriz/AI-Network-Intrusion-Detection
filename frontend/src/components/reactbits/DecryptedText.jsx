// React Bits–style DecryptedText heading reveal.
// Renders the final text immediately with zero scramble under prefers-reduced-motion: reduce.
import { useEffect, useState } from "react";
import { prefersCalm } from "../../motion.js";

const GLYPHS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789#/_";

export default function DecryptedText({ text, className = "" }) {
  const [shown, setShown] = useState(text);

  useEffect(() => {
    if (prefersCalm()) {
      setShown(text);
      return undefined;
    }
    let frame = 0;
    const totalFrames = Math.min(20, Math.max(10, text.length));
    const timer = window.setInterval(() => {
      frame += 1;
      const revealed = Math.floor((frame / totalFrames) * text.length);
      if (revealed >= text.length) {
        setShown(text);
        window.clearInterval(timer);
        return;
      }
      let next = "";
      for (let i = 0; i < text.length; i++) {
        const ch = text[i];
        if (i < revealed || ch === " ") {
          next += ch;
        } else {
          next += GLYPHS[(i * 7 + frame * 5) % GLYPHS.length];
        }
      }
      setShown(next);
    }, 32);
    return () => window.clearInterval(timer);
  }, [text]);

  return (
    <span className={`rb-decrypt ${className}`}>
      <span className="rb-sr-only">{text}</span>
      <span aria-hidden="true">{shown}</span>
    </span>
  );
}
