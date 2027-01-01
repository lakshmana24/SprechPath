import { useEffect, useMemo, useRef } from "react";
import { prefersReducedMotion } from "../../lib/motion";

interface HeartBurstOverlayProps {
  origin: { x: number; y: number } | null;
  onComplete: () => void;
}

const HEART_COLORS = [
  "#e11d48",
  "#ec4899",
  "#f43f5e",
  "#9e1b4c",
  "#7c3aed",
  "#fb7185",
  "#f59e0b",
];

function drawHeart(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  size: number,
  rotation: number,
  color: string,
  alpha: number,
) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(rotation);
  ctx.globalAlpha = Math.max(0, Math.min(1, alpha));
  ctx.fillStyle = color;
  ctx.beginPath();
  const s = size * 0.5;
  ctx.moveTo(0, s * 0.35);
  ctx.bezierCurveTo(s * 0.9, -s * 0.65, s * 1.9, s * 0.45, 0, s * 1.65);
  ctx.bezierCurveTo(-s * 1.9, s * 0.45, -s * 0.9, -s * 0.65, 0, s * 0.35);
  ctx.closePath();
  ctx.fill();
  ctx.restore();
}

/**
 * Full-screen burst of ~220 hearts radiating from the clicked card before
 * transitioning into the Love simulation conversation.
 */
export function HeartBurstOverlay({
  origin,
  onComplete,
}: HeartBurstOverlayProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;

  useEffect(() => {
    if (!origin) {
      return;
    }
    if (prefersReducedMotion()) {
      onCompleteRef.current();
      return;
    }

    const canvas = canvasRef.current;
    if (!canvas) {
      onCompleteRef.current();
      return;
    }
    const ctx = canvas.getContext("2d");
    if (!ctx) {
      onCompleteRef.current();
      return;
    }

    const dpr = window.devicePixelRatio || 1;
    const width = window.innerWidth;
    const height = window.innerHeight;
    canvas.width = Math.floor(width * dpr);
    canvas.height = Math.floor(height * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

    const particles = Array.from({ length: 220 }, () => {
      const angle = Math.random() * Math.PI * 2;
      const speed = 2.5 + Math.random() * 11.5;
      return {
        x: origin.x,
        y: origin.y,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 2.2,
        size: 10 + Math.random() * 18,
        rotation: (Math.random() - 0.5) * 0.8,
        vRot: (Math.random() - 0.5) * 0.12,
        color: HEART_COLORS[Math.floor(Math.random() * HEART_COLORS.length)]!,
        drag: 0.965 + Math.random() * 0.02,
      };
    });

    const durationMs = 880;
    const started = performance.now();
    let rafId = 0;

    function tick(now: number) {
      const elapsed = now - started;
      const progress = Math.min(1, elapsed / durationMs);
      ctx!.clearRect(0, 0, width, height);

      for (const p of particles) {
        p.vx *= p.drag;
        p.vy = p.vy * p.drag + 0.06;
        p.x += p.vx;
        p.y += p.vy;
        p.rotation += p.vRot;
        const alpha = progress < 0.65 ? 0.95 : 0.95 * (1 - (progress - 0.65) / 0.35);
        drawHeart(ctx!, p.x, p.y, p.size, p.rotation, p.color, alpha);
      }

      if (elapsed < durationMs) {
        rafId = window.requestAnimationFrame(tick);
      } else {
        onCompleteRef.current();
      }
    }

    rafId = window.requestAnimationFrame(tick);
    return () => window.cancelAnimationFrame(rafId);
  }, [origin]);

  if (!origin) {
    return null;
  }

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 h-screen w-screen"
      style={{ zIndex: "var(--rz-z-toast)" }}
    />
  );
}

/**
 * Ambient floating hearts around the page while the Love simulation is active.
 */
export function FloatingHeartsBackground() {
  const hearts = useMemo(
    () =>
      Array.from({ length: 24 }, (_, idx) => ({
        id: idx,
        leftPct: (idx * 4.2 + (idx % 3) * 1.7) % 96 + 2,
        sizePx: 14 + (idx % 5) * 5,
        durationSec: 7 + (idx % 6) * 1.8,
        delaySec: -(idx * 0.9),
        color: HEART_COLORS[idx % HEART_COLORS.length]!,
        opacity: 0.18 + (idx % 4) * 0.06,
      })),
    [],
  );

  return (
    <div
      aria-hidden="true"
      className="rz-floating-hearts pointer-events-none fixed inset-0 overflow-hidden"
      style={{ zIndex: 1 }}
    >
      {hearts.map((h) => (
        <span
          key={h.id}
          className="rz-floating-heart"
          style={{
            left: `${h.leftPct}%`,
            fontSize: `${h.sizePx}px`,
            color: h.color,
            opacity: h.opacity,
            animationDuration: `${h.durationSec}s`,
            animationDelay: `${h.delaySec}s`,
          }}
        >
          ♥
        </span>
      ))}
    </div>
  );
}
