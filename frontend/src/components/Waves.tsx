"use client";
import { useEffect, useRef } from "react";

export default function Waves({ playing }: { playing: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const time = useRef(0);
  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    let id = 0, last = 0;
    let width = 0, height = 0;
    function draw(now: number) {
      if (!canvas || !ctx) return;
      if (playing && last) time.current += Math.min(now - last, 50) * 0.00015;
      last = now;
      ctx.clearRect(0, 0, width, height);
      const phase = time.current;
      for (let k = 0; k < 43; k++) {
        const r = (k / 42 - 0.5) * 2;
        ctx.beginPath();
        for (let x = 0; x <= width + 8; x += 8) {
          const p = x / width;
          const envelope = Math.pow(Math.abs(Math.cos(p * Math.PI)), 2.1);
          const center = height * (0.31 + 0.06 * Math.sin(2 * Math.PI * p + 0.2)) + 22 * Math.sin(p * 7 - phase);
          const y = center + r * height * 0.46 * envelope * Math.cos(2.8 * p - 0.4 + 0.13 * Math.sin(phase));
          if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        }
        ctx.strokeStyle = "rgba(137,219,173,0.13)";
        ctx.lineWidth = 0.72;
        ctx.stroke();
      }
      if (playing) id = requestAnimationFrame(draw);
    }
    function resize() {
      if (!canvas || !ctx) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      width = canvas.clientWidth; height = canvas.clientHeight;
      canvas.width = Math.round(width * dpr); canvas.height = Math.round(height * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cancelAnimationFrame(id);
      last = 0;
      draw(performance.now());
    }
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    resize();
    return () => { ro.disconnect(); cancelAnimationFrame(id); };
  }, [playing]);
  return <canvas ref={ref} className="waves" aria-hidden="true" />;
}
