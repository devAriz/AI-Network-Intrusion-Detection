// React Bits–style ShinyText badge with an optional sweep shimmer (static under reduced motion).
import "./reactbits.css";

export default function ShinyBadge({ children, tone = "accent", className = "" }) {
  return <span className={`rb-shiny rb-shiny-${tone} ${className}`}>{children}</span>;
}
