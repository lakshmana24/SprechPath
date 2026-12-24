import type {
  InputHTMLAttributes,
  ReactNode,
  TextareaHTMLAttributes,
} from "react";
import { Badge, type BadgeTone } from "./Primitives";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
}

export function Input({ label, error, id, className = "", ...rest }: InputProps) {
  const inputId = id ?? `rz-input-${label.toLowerCase().replace(/\s+/g, "-")}`;
  return (
    <label htmlFor={inputId} className="block space-y-1.5">
      <span
        className="text-xs font-semibold"
        style={{ color: "var(--rz-text-secondary)" }}
      >
        {label}
      </span>
      <input
        id={inputId}
        className={`rz-input ${className}`.trim()}
        aria-invalid={Boolean(error) || undefined}
        style={error ? { borderColor: "var(--rz-danger)" } : undefined}
        {...rest}
      />
      {error && (
        <span className="block text-xs" style={{ color: "var(--rz-danger)" }}>
          {error}
        </span>
      )}
    </label>
  );
}

export interface TextareaProps
  extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string;
  hint?: string;
}

export function Textarea({
  label,
  hint,
  id,
  className = "",
  ...rest
}: TextareaProps) {
  const areaId = id ?? `rz-textarea-${label.toLowerCase().replace(/\s+/g, "-")}`;
  return (
    <label htmlFor={areaId} className="block space-y-1.5">
      <span
        className="text-xs font-semibold"
        style={{ color: "var(--rz-text-secondary)" }}
      >
        {label}
      </span>
      <textarea
        id={areaId}
        className={`rz-input min-h-[112px] py-2.5 ${className}`.trim()}
        {...rest}
      />
      {hint && (
        <span className="block text-xs" style={{ color: "var(--rz-text-muted)" }}>
          {hint}
        </span>
      )}
    </label>
  );
}

export interface ToastProps {
  tone?: "neutral" | "success" | "warning" | "danger";
  title: string;
  description?: string;
  onDismiss?: () => void;
}

export function Toast({
  tone = "neutral",
  title,
  description,
  onDismiss,
}: ToastProps) {
  const borderMap = {
    neutral: "var(--rz-border-strong)",
    success: "var(--rz-success-border)",
    warning: "var(--rz-warning-border)",
    danger: "var(--rz-danger-border)",
  };
  return (
    <div
      role="status"
      aria-live="polite"
      className="rz-card flex items-start justify-between gap-4 p-4"
      style={{
        borderLeftWidth: 4,
        borderLeftColor: borderMap[tone],
      }}
    >
      <div>
        <p className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
          {title}
        </p>
        {description && (
          <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
            {description}
          </p>
        )}
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="rz-btn rz-btn-ghost rz-btn-sm"
          aria-label="Dismiss notification"
        >
          Dismiss
        </button>
      )}
    </div>
  );
}

export interface TableColumn<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  align?: "left" | "right";
}

export interface TableProps<T> {
  columns: TableColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  caption: string;
}

export function Table<T>({ columns, rows, rowKey, caption }: TableProps<T>) {
  return (
    <div
      className="overflow-x-auto rounded-xl border"
      style={{
        backgroundColor: "var(--rz-surface)",
        borderColor: "var(--rz-border)",
      }}
    >
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr
            style={{
              backgroundColor: "var(--rz-surface-subtle)",
              borderBottom: "1px solid var(--rz-border)",
            }}
          >
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                className={`px-4 py-2.5 text-xs font-semibold uppercase tracking-wide ${
                  col.align === "right" ? "text-right" : ""
                }`}
                style={{ color: "var(--rz-text-muted)" }}
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr
              key={rowKey(row)}
              style={{ borderTop: "1px solid var(--rz-border)" }}
            >
              {columns.map((col) => (
                <td
                  key={col.key}
                  className={`px-4 py-3 ${col.align === "right" ? "text-right" : ""}`}
                  style={{ color: "var(--rz-ink)" }}
                >
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Skeleton({
  height = 16,
  width = "100%",
  className = "",
}: {
  height?: number;
  width?: number | string;
  className?: string;
}) {
  return (
    <div
      aria-hidden="true"
      className={`rz-skeleton ${className}`.trim()}
      style={{ height, width }}
    />
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div
      className="rounded-xl border border-dashed p-6 text-center"
      style={{
        backgroundColor: "var(--rz-surface-subtle)",
        borderColor: "var(--rz-border-strong)",
      }}
    >
      <p className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
        {title}
      </p>
      <p
        className="mx-auto mt-1 max-w-md text-xs"
        style={{ color: "var(--rz-text-muted)" }}
      >
        {description}
      </p>
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

export function ErrorState({
  title = "Something went wrong",
  message,
  action,
}: {
  title?: string;
  message: string;
  action?: ReactNode;
}) {
  return (
    <div
      role="alert"
      className="rounded-xl border p-5"
      style={{
        backgroundColor: "var(--rz-danger-bg)",
        borderColor: "var(--rz-danger-border)",
        color: "var(--rz-danger)",
      }}
    >
      <p className="text-sm font-semibold">{title}</p>
      <p className="mt-1 text-xs">{message}</p>
      {action && <div className="mt-3">{action}</div>}
    </div>
  );
}

export function PageHeader({
  badge,
  badgeTone = "brand",
  title,
  description,
  actions,
}: {
  badge?: string;
  badgeTone?: BadgeTone;
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <header
      className="flex flex-wrap items-start justify-between gap-4 border-b pb-5"
      style={{ borderColor: "var(--rz-border)" }}
    >
      <div className="space-y-1.5">
        {badge && <Badge tone={badgeTone}>{badge}</Badge>}
        <h1
          className="text-2xl font-bold tracking-tight"
          style={{ color: "var(--rz-ink)" }}
        >
          {title}
        </h1>
        {description && (
          <p className="max-w-2xl text-sm" style={{ color: "var(--rz-text-muted)" }}>
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  );
}
