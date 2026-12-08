"use client";

import { useEffect, useRef } from "react";

// Neon white cubes falling behind every page. One canvas, mounted once in the root layout.
// Real 3D wireframe cubes (rotate on X/Y, depth scales size/speed/alpha) + a pre-rendered glow sprite
// (shadowBlur per cube would be far slower).
const COUNT = 70;
const V: [number, number, number][] = [
  [-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
  [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1],
];
const E = [[0, 1], [1, 2], [2, 3], [3, 0], [4, 5], [5, 6], [6, 7], [7, 4], [0, 4], [1, 5], [2, 6], [3, 7]];

type P = { x: number; y: number; z: number; s: number; rx: number; ry: number; vx: number; vy: number; vr: number };

export default function CubeRain() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const cv = ref.current!;
    const ctx = cv.getContext("2d")!;
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0, h = 0, raf = 0;

    const glow = document.createElement("canvas");
    glow.width = glow.height = 64;
    const g = glow.getContext("2d")!;
    const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    grad.addColorStop(0, "rgba(255,255,255,.55)");
    grad.addColorStop(0.35, "rgba(255,255,255,.12)");
    grad.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, 64, 64);

    const spawn = (top: boolean): P => {
      const z = Math.random(); // 0 far .. 1 near
      return {
        x: Math.random() * w, y: top ? -30 : Math.random() * h, z,
        s: 3 + z * 9,
        rx: Math.random() * 6.28, ry: Math.random() * 6.28,
        vx: (Math.random() - 0.5) * 0.12,
        vy: 0.25 + z * 0.9,
        vr: (Math.random() - 0.5) * 0.02,
      };
    };
    let ps: P[] = [];

    const resize = () => {
      const d = Math.min(devicePixelRatio || 1, 2);
      w = innerWidth; h = innerHeight;
      cv.width = w * d; cv.height = h * d;
      ctx.setTransform(d, 0, 0, d, 0, 0);
      ps = Array.from({ length: COUNT }, () => spawn(false));
    };

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      ctx.globalCompositeOperation = "lighter";
      for (const p of ps) {
        if (!still) {
          p.y += p.vy; p.x += p.vx; p.rx += p.vr; p.ry += p.vr * 1.3;
          if (p.y > h + 30) Object.assign(p, spawn(true));
        }
        const a = 0.25 + p.z * 0.75;
        const gs = p.s * 5;
        ctx.globalAlpha = a * 0.6;
        ctx.drawImage(glow, p.x - gs, p.y - gs, gs * 2, gs * 2);

        const cx = Math.cos(p.rx), sx = Math.sin(p.rx), cy = Math.cos(p.ry), sy = Math.sin(p.ry);
        const pts = V.map(([x, y, z]) => {
          const y1 = y * cx - z * sx, z1 = y * sx + z * cx;
          return [p.x + (x * cy + z1 * sy) * p.s * 0.6, p.y + y1 * p.s * 0.6];
        });
        ctx.globalAlpha = a;
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 0.6 + p.z * 0.9;
        ctx.beginPath();
        for (const [i, j] of E) { ctx.moveTo(pts[i][0], pts[i][1]); ctx.lineTo(pts[j][0], pts[j][1]); }
        ctx.stroke();
      }
      if (!still) raf = requestAnimationFrame(draw);
    };

    resize();
    draw();
    addEventListener("resize", resize);
    return () => { cancelAnimationFrame(raf); removeEventListener("resize", resize); };
  }, []);

  return <canvas ref={ref} aria-hidden className="pointer-events-none fixed inset-0 -z-10 size-full" />;
}
