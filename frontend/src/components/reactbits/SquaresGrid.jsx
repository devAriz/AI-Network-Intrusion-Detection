// React Bits–style animated grid canvas background (inspired by react-bits "Squares").
// Freezes cleanly to a static grid when prefers-reduced-motion: reduce is active.
import { useEffect, useRef } from "react";
import { prefersCalm } from "../../motion.js";
import "./reactbits.css";

export default function SquaresGrid({
  squareSize = 38,
  speed = 0.28,
  borderColor = "rgba(121, 228, 207, 0.14)",
  accentColor = "rgba(121, 228, 207, 0.16)",
  className = "",
}) {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return undefined;
    const ctx = canvas.getContext("2d");
    if (!ctx) return undefined;

    const calm = prefersCalm();
    let offset = 0;
    let rafId = 0;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(rect.width * dpr));
      canvas.height = Math.max(1, Math.floor(rect.height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const draw = () => {
      const w = canvas.clientWidth || 1;
      const h = canvas.clientHeight || 1;
      ctx.clearRect(0, 0, w, h);

      const shift = calm ? 0 : offset % squareSize;
      ctx.strokeStyle = borderColor;
      ctx.lineWidth = 1;

      // Subtle glowing intersections on a few deterministic tiles
      for (let x = -squareSize + shift; x < w + squareSize; x += squareSize) {
        for (let y = -squareSize + shift; y < h + squareSize; y += squareSize) {
          const col = Math.floor((x - shift) / squareSize);
          const row = Math.floor((y - shift) / squareSize);
          if (((col * 7 + row * 13) & 15) === 3) {
            ctx.fillStyle = accentColor;
            ctx.fillRect(x + 1, y + 1, squareSize - 2, squareSize - 2);
          }
          ctx.strokeRect(x + 0.5, y + 0.5, squareSize, squareSize);
        }
      }

      // Soft radial vignette so text on top stays high-contrast
      const grad = ctx.createRadialGradient(w * 0.5, h * 0.4, 20, w * 0.5, h * 0.5, Math.max(w, h) * 0.72);
      grad.addColorStop(0, "rgba(10, 17, 27, 0.10)");
      grad.addColorStop(1, "rgba(10, 17, 27, 0.90)");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, w, h);
    };

    resize();
    draw();

    const onResize = () => {
      resize();
      draw();
    };
    window.addEventListener("resize", onResize);

    if (!calm) {
      const tick = () => {
        offset += speed;
        draw();
        rafId = window.requestAnimationFrame(tick);
      };
      rafId = window.requestAnimationFrame(tick);
    }

    return () => {
      window.removeEventListener("resize", onResize);
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [squareSize, speed, borderColor, accentColor]);

  return <canvas ref={canvasRef} className={`rb-squares ${className}`} aria-hidden="true" />;
}
