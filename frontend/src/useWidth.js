import { useLayoutEffect, useState } from "react";

// CSS sizes the drawing area. Keep projection and pointer coordinates in the
// same pixels as the rendered chart, including after a projector resize.
export function useElementSize(ref) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) return undefined;
    const observer = new ResizeObserver(([{ contentRect }]) => {
      const width = Math.floor(contentRect.width);
      const height = Math.floor(contentRect.height);
      setSize((old) => old.width === width && old.height === height ? old : { width, height });
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref]);
  return size;
}

export default function useWidth(ref) {
  return useElementSize(ref).width;
}
