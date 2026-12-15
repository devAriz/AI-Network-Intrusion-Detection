// Whether to keep the page still: Windows' "Animation effects" switch (and other systems'
// reduce-motion settings) reach the page as this media query. If the browser can't answer,
// keep still, which is always safe.
export function prefersCalm() {
  try {
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  } catch {
    return true;
  }
}
