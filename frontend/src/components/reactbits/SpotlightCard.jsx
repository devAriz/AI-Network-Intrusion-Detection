// React Bits–style SpotlightCard: subtle pointer-tracking radial highlight over dark surfaces.
// Respects prefers-reduced-motion (no pointer tracking) and full keyboard focus-within outlines.
import { useRef } from "react";
import { prefersCalm } from "../../motion.js";
import "./reactbits.css";

export default function SpotlightCard({
  as: Tag = "div",
  spotlightColor = "rgba(121, 228, 207, 0.18)",
  className = "",
  style,
  children,
  ...rest
}) {
  const ref = useRef(null);

  const handleMove = (event) => {
    if (prefersCalm() || !ref.current) return;
    const rect = ref.current.getBoundingClientRect();
    ref.current.style.setProperty("--rb-spot-x", `${event.clientX - rect.left}px`);
    ref.current.style.setProperty("--rb-spot-y", `${event.clientY - rect.top}px`);
  };

  return (
    <Tag
      ref={ref}
      onPointerMove={handleMove}
      className={`rb-spotlight ${className}`}
      style={{ "--rb-spot-color": spotlightColor, ...style }}
      {...rest}
    >
      {children}
    </Tag>
  );
}
