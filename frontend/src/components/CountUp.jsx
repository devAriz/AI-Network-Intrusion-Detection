import { useEffect, useRef, useState } from "react";
import { formatCount } from "../overview.js";
import { prefersCalm } from "../motion.js";

/**
 * A count that runs to its new value in half a second when it first appears or changes, so
 * a new file or model visibly updates the totals. With reduced motion it simply shows the
 * value. The final number is always the exact value.
 */
export default function CountUp({ value, ms = 500 }) {
  const [shown, setShown] = useState(() => (prefersCalm() ? value : 0));
  const current = useRef(shown);
  useEffect(() => {
    if (prefersCalm()) {
      current.current = value;
      setShown(value);
      return undefined;
    }
    const begin = current.current;
    const start = performance.now();
    let frame = 0;
    const step = (now) => {
      const t = Math.min(1, (now - start) / ms);
      const next = Math.round(begin + (value - begin) * (1 - (1 - t) ** 3));
      current.current = next;
      setShown(next);
      if (t < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(frame);
  }, [value, ms]);
  return formatCount(shown);
}
