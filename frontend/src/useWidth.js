import { useLayoutEffect, useState } from "react";

// The width of an element in pixels, kept up to date when the window or layout changes,
// so a chart can draw itself at exactly the size it has.
export default function useWidth(ref) {
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) return undefined;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}
