import { useEffect, useRef, useState } from "react";
import { formatCount } from "../overview.js";
import { animate, prefersCalm } from "../motion.js";

/**
 * A count that runs to its new value in half a second when it first appears or changes, so
 * a new file or model visibly updates the totals. With reduced motion it simply shows the
 * value. Every number shown lies between the old and the new value, and the final number
 * is always the exact value.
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
    return animate(ms, (e) => {
      const next = Math.round(begin + (value - begin) * e);
      current.current = next;
      setShown(next);
    });
  }, [value, ms]);
  return formatCount(shown);
}
