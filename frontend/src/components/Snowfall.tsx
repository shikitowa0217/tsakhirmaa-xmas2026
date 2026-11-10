"use client";

import { useEffect, useRef } from "react";

type Flake = { x: number; y: number; r: number; speed: number; drift: number; phase: number; alpha: number };

/**
 * Дэвсгэр дээгүүр байнга орж буй цас (canvas).
 * Агуулгын ард (z-index: -1) байрлана — шилэн картуудын ард бүдгэрч харагдана.
 */
export default function Snowfall() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let width = 0;
    let height = 0;
    let flakes: Flake[] = [];
    let frame = 0;
    let last = performance.now();

    const make = (y?: number): Flake => {
      const r = Math.random() * 2.2 + 0.8;
      return {
        x: Math.random() * width,
        y: y ?? Math.random() * height,
        r,
        speed: r * 18 + Math.random() * 15, // px/сек — том ширхэг хурдан
        drift: Math.random() * 20 + 8,
        phase: Math.random() * Math.PI * 2,
        alpha: Math.random() * 0.5 + 0.35,
      };
    };

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = width * dpr;
      canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      // Дэлгэцийн хэмжээнээс хамаарч тоо (гар утсанд цөөн).
      const count = Math.round(Math.min(140, (width * height) / 14000) * (reduced ? 0.4 : 1));
      flakes = Array.from({ length: count }, () => make());
    };

    const draw = () => {
      ctx.clearRect(0, 0, width, height);
      ctx.fillStyle = "#fff";
      for (const f of flakes) {
        ctx.globalAlpha = f.alpha;
        ctx.beginPath();
        ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
    };

    const tick = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      for (const f of flakes) {
        f.phase += dt;
        f.y += f.speed * dt;
        f.x += Math.sin(f.phase) * f.drift * dt;
        if (f.y - f.r > height) Object.assign(f, make(-f.r * 2));
        if (f.x > width + 5) f.x = -5;
        if (f.x < -5) f.x = width + 5;
      }
      draw();
      frame = requestAnimationFrame(tick);
    };

    resize();
    window.addEventListener("resize", resize);

    if (reduced) {
      draw(); // хөдөлгөөн багасгах тохиргоотой бол зөвхөн зогсонги цас
    } else {
      frame = requestAnimationFrame(tick);
    }

    // Таб нуугдсан үед зогсооно.
    const onVisibility = () => {
      cancelAnimationFrame(frame);
      if (!document.hidden && !reduced) {
        last = performance.now();
        frame = requestAnimationFrame(tick);
      }
    };
    document.addEventListener("visibilitychange", onVisibility);

    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, []);

  return (
    <canvas
      ref={ref}
      aria-hidden="true"
      style={{ position: "fixed", inset: 0, width: "100%", height: "100%", zIndex: -1, pointerEvents: "none" }}
    />
  );
}
