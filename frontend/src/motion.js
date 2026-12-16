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

// The longest time one frame may move an animation forward. A busy moment (the first
// drawing of the page can take a quarter of a second) then slows the animation a little
// instead of jumping straight to the end, so the movement is still seen.
export const MAX_FRAME_STEP = 100;

/**
 * Plays an animation over `ms` milliseconds of frames. `draw(e)` receives the progress e,
 * from exactly 0 on the first frame to exactly 1 on the last, eased (fast start, gentle
 * stop). Returns a function that stops it.
 *
 * Time is counted from the first frame, not from when this is called: a frame's timestamp
 * can be earlier than the moment the animation was started after the page was busy. That
 * once gave negative progress, and the Overview count briefly showed "-2" while loading.
 */
export function animate(ms, draw) {
  let frame = 0;
  let previous = null;
  let elapsed = 0;
  const step = (now) => {
    if (previous !== null) elapsed += Math.min(MAX_FRAME_STEP, Math.max(0, now - previous));
    previous = now;
    // A length of zero (or less) means "jump to the end": dividing by it would give NaN.
    const t = ms > 0 ? Math.min(1, elapsed / ms) : 1;
    draw(1 - (1 - t) ** 3);
    if (t < 1) frame = requestAnimationFrame(step);
  };
  frame = requestAnimationFrame(step);
  return () => cancelAnimationFrame(frame);
}
