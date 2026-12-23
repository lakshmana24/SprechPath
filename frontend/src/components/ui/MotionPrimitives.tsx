import { useEffect, useState } from "react";
import { prefersReducedMotion } from "../../lib/motion";

interface ProgressBarProps {
  value: number;
  max: number;
  label: string;
}

export function ProgressBar({ value, max, label }: ProgressBarProps) {
  const safeMax = Math.max(1, max);
  const pct = Math.min(100, Math.max(0, Math.round((value / safeMax) * 100)));
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs text-slate-600">
        <span>{label}</span>
        <span className="font-mono font-semibold text-slate-900">
          {value}/{max} ({pct}%)
        </span>
      </div>
      <div
        role="progressbar"
        aria-label={label}
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={safeMax}
        className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200"
      >
        <div
          className="rz-progress-fill h-full rounded-full bg-slate-900 transition-all duration-300"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

interface AnimatedCounterProps {
  value: number;
  decimals?: number;
  suffix?: string;
}

export function AnimatedCounter({
  value,
  decimals = 0,
  suffix = "",
}: AnimatedCounterProps) {
  const [display, setDisplay] = useState(() =>
    prefersReducedMotion() ? value : 0,
  );

  useEffect(() => {
    if (prefersReducedMotion() || value === 0) {
      setDisplay(value);
      return;
    }

    let rafId = 0;
    const duration = 600;
    const started = performance.now();

    const step = (now: number) => {
      const progress = Math.min(1, (now - started) / duration);
      const eased = 1 - Math.pow(1 - progress, 3);
      setDisplay(value * eased);
      if (progress < 1) {
        rafId = window.requestAnimationFrame(step);
      } else {
        setDisplay(value);
      }
    };

    rafId = window.requestAnimationFrame(step);
    return () => window.cancelAnimationFrame(rafId);
  }, [value]);

  const formatted =
    decimals > 0 ? display.toFixed(decimals) : String(Math.round(display));
  return (
    <span>
      {formatted}
      {suffix}
    </span>
  );
}

interface BotAvatarProps {
  state: "listening" | "thinking" | "speaking" | "idle";
  speakerLabel?: string;
}

export function BotAvatar({
  state,
  speakerLabel = "AI Examiner & Partner",
}: BotAvatarProps) {
  const badgeText =
    state === "speaking"
      ? "Speaking"
      : state === "thinking"
        ? "Thinking..."
        : state === "listening"
          ? "Listening"
          : "Standby";

  const ringClass =
    state === "speaking"
      ? "rz-avatar-speaking border-sky-400 bg-sky-100 text-sky-900"
      : state === "thinking"
        ? "border-amber-400 bg-amber-100 text-amber-900"
        : state === "listening"
          ? "border-emerald-400 bg-emerald-100 text-emerald-900"
          : "border-slate-300 bg-slate-100 text-slate-700";

  return (
    <div
      className="flex items-center gap-3 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5"
      aria-live="polite"
    >
      <div
        className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full border-2 ${ringClass}`}
        aria-hidden="true"
      >
        {state === "speaking" ? (
          <svg viewBox="0 0 24 24" className="h-5 w-5 fill-current">
            <path d="M12 3a4 4 0 0 1 4 4v5a4 4 0 1 1-8 0V7a4 4 0 0 1 4-4zm-7 9a1 1 0 0 1 2 0 5 5 0 0 0 10 0 1 1 0 1 1 2 0 7.002 7.002 0 0 1-6 6.93V21h2a1 1 0 1 1 0 2H9a1 1 0 1 1 0-2h2v-2.07A7.002 7.002 0 0 1 5 12z" />
          </svg>
        ) : state === "thinking" ? (
          <span className="text-xs font-bold tracking-widest">...</span>
        ) : (
          <svg viewBox="0 0 24 24" className="h-5 w-5 fill-current">
            <path d="M12 12a4.5 4.5 0 1 0-4.5-4.5A4.5 4.5 0 0 0 12 12zm0 2c-4.142 0-7.5 2.015-7.5 4.5V20h15v-1.5c0-2.485-3.358-4.5-7.5-4.5z" />
          </svg>
        )}
      </div>
      <div className="min-w-0">
        <p className="truncate text-xs font-semibold text-slate-900">
          {speakerLabel}
        </p>
        <p className="text-xs text-slate-600">State: {badgeText}</p>
      </div>
    </div>
  );
}

interface MicWaveformProps {
  levels: number[];
  active: boolean;
  label: string;
}

export function MicWaveform({ levels, active, label }: MicWaveformProps) {
  const safeLevels =
    levels.length > 0 ? levels : [0.15, 0.2, 0.18, 0.22, 0.18, 0.2, 0.15, 0.12];

  return (
    <div
      className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2"
      aria-label={label}
    >
      <span className="text-[11px] font-medium text-slate-600">{label}</span>
      <div className="flex h-6 items-end gap-1" aria-hidden="true">
        {safeLevels.map((lvl, idx) => {
          const pct = active ? Math.max(18, Math.min(100, Math.round(lvl * 100))) : 18;
          return (
            <span
              key={idx}
              className={`rz-wave-bar w-1 rounded-full ${
                active ? "bg-emerald-600" : "bg-slate-300"
              }`}
              style={{ height: `${pct}%` }}
            />
          );
        })}
      </div>
    </div>
  );
}
