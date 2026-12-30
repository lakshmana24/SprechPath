import type { ButtonHTMLAttributes, ReactNode } from "react";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger";
export type ButtonSize = "md" | "sm";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  children: ReactNode;
}

export function Button({
  variant = "primary",
  size = "md",
  className = "",
  type = "button",
  children,
  ...rest
}: ButtonProps) {
  const variantClass = `rz-btn-${variant}`;
  const sizeClass = size === "sm" ? "rz-btn-sm" : "";
  return (
    <button
      type={type}
      className={`rz-btn ${variantClass} ${sizeClass} ${className}`.trim()}
      {...rest}
    >
      {children}
    </button>
  );
}

export interface IconButtonProps
  extends ButtonHTMLAttributes<HTMLButtonElement> {
  label: string;
  variant?: ButtonVariant;
  children: ReactNode;
}

export function IconButton({
  label,
  variant = "secondary",
  className = "",
  type = "button",
  children,
  ...rest
}: IconButtonProps) {
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      className={`rz-btn rz-btn-${variant} ${className}`.trim()}
      style={{ width: 44, padding: 0 }}
      {...rest}
    >
      {children}
    </button>
  );
}

export type BadgeTone =
  | "neutral"
  | "brand"
  | "reading"
  | "listening"
  | "writing"
  | "speaking"
  | "lesen"
  | "hoeren"
  | "schreiben"
  | "sprechen"
  | "mock"
  | "sim"
  | "success"
  | "warning"
  | "danger";

const BADGE_STYLES: Record<BadgeTone, { bg: string; fg: string; border: string }> = {
  neutral: {
    bg: "var(--rz-surface-muted)",
    fg: "var(--rz-text-secondary)",
    border: "var(--rz-border)",
  },
  brand: {
    bg: "var(--rz-brand-soft)",
    fg: "var(--rz-brand-soft-text)",
    border: "var(--rz-brand-border)",
  },
  reading: {
    bg: "var(--rz-lesen-bg)",
    fg: "var(--rz-lesen)",
    border: "var(--rz-lesen-border)",
  },
  listening: {
    bg: "var(--rz-hoeren-bg)",
    fg: "var(--rz-hoeren)",
    border: "var(--rz-hoeren-border)",
  },
  writing: {
    bg: "var(--rz-schreiben-bg)",
    fg: "var(--rz-schreiben)",
    border: "var(--rz-schreiben-border)",
  },
  speaking: {
    bg: "var(--rz-sprechen-bg)",
    fg: "var(--rz-sprechen)",
    border: "var(--rz-sprechen-border)",
  },
  lesen: {
    bg: "var(--rz-lesen-bg)",
    fg: "var(--rz-lesen)",
    border: "var(--rz-lesen-border)",
  },
  hoeren: {
    bg: "var(--rz-hoeren-bg)",
    fg: "var(--rz-hoeren)",
    border: "var(--rz-hoeren-border)",
  },
  schreiben: {
    bg: "var(--rz-schreiben-bg)",
    fg: "var(--rz-schreiben)",
    border: "var(--rz-schreiben-border)",
  },
  sprechen: {
    bg: "var(--rz-sprechen-bg)",
    fg: "var(--rz-sprechen)",
    border: "var(--rz-sprechen-border)",
  },
  mock: {
    bg: "var(--rz-mock-bg)",
    fg: "var(--rz-mock)",
    border: "var(--rz-mock-border)",
  },
  sim: {
    bg: "var(--rz-sim-bg)",
    fg: "var(--rz-sim)",
    border: "var(--rz-sim-border)",
  },
  success: {
    bg: "var(--rz-success-bg)",
    fg: "var(--rz-success)",
    border: "var(--rz-success-border)",
  },
  warning: {
    bg: "var(--rz-warning-bg)",
    fg: "var(--rz-warning)",
    border: "var(--rz-warning-border)",
  },
  danger: {
    bg: "var(--rz-danger-bg)",
    fg: "var(--rz-danger)",
    border: "var(--rz-danger-border)",
  },
};

export interface BadgeProps {
  tone?: BadgeTone;
  children: ReactNode;
  className?: string;
}

export function Badge({ tone = "neutral", children, className = "" }: BadgeProps) {
  const s = BADGE_STYLES[tone];
  return (
    <span
      className={`rz-badge ${className}`.trim()}
      style={{
        backgroundColor: s.bg,
        color: s.fg,
        borderColor: s.border,
      }}
    >
      {children}
    </span>
  );
}

export interface CardProps {
  children: ReactNode;
  className?: string;
  accent?: BadgeTone;
  interactive?: boolean;
}

export function Card({
  children,
  className = "",
  accent,
  interactive = false,
}: CardProps) {
  const topColor = accent ? BADGE_STYLES[accent].fg : undefined;
  return (
    <div
      className={`rz-card p-5 ${interactive ? "rz-skill-card" : ""} ${className}`.trim()}
      style={topColor ? { borderTopWidth: 4, borderTopColor: topColor } : undefined}
    >
      {children}
    </div>
  );
}
