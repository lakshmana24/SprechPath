/**
 * Zero-dependency accessible UI wrappers implementing the same exported API
 * (Dialog, Select, Tabs, Tooltip, TooltipProvider) so Radix UI internals can
 * be swapped back in later without changing consuming pages.
 */

import {
  cloneElement,
  isValidElement,
  useEffect,
  useId,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactElement,
  type ReactNode,
} from "react";

/* ---- Dialog (native <dialog> with showModal()) ---- */

export interface DialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: string;
  description?: string;
  trigger?: ReactNode;
  children: ReactNode;
}

export function Dialog({
  open,
  onOpenChange,
  title,
  description,
  trigger,
  children,
}: DialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const titleId = useId();
  const descId = useId();

  useEffect(() => {
    const el = dialogRef.current;
    if (!el) {
      return;
    }
    if (open && !el.open) {
      if (typeof el.showModal === "function") {
        el.showModal();
      } else {
        el.setAttribute("open", "");
      }
    } else if (!open && el.open) {
      if (typeof el.close === "function") {
        el.close();
      } else {
        el.removeAttribute("open");
      }
    }
  }, [open]);

  function handleTriggerClick() {
    onOpenChange(true);
  }

  const triggerNode =
    trigger && isValidElement<{ onClick?: () => void }>(trigger)
      ? cloneElement(trigger as ReactElement<{ onClick?: () => void }>, {
          onClick: () => {
            const existing = (trigger as ReactElement<{ onClick?: () => void }>)
              .props.onClick;
            existing?.();
            handleTriggerClick();
          },
        })
      : trigger;

  return (
    <>
      {triggerNode}
      <dialog
        ref={dialogRef}
        aria-labelledby={titleId}
        aria-describedby={description ? descId : undefined}
        className="rz-card rz-dialog m-auto w-[calc(100%-2rem)] max-w-md p-6"
        style={{
          backgroundColor: "var(--rz-surface)",
          color: "var(--rz-ink)",
          borderColor: "var(--rz-border)",
          zIndex: "var(--rz-z-dialog)",
        }}
        onCancel={(e) => {
          e.preventDefault();
          onOpenChange(false);
        }}
        onClick={(e) => {
          if (e.target === dialogRef.current) {
            onOpenChange(false);
          }
        }}
      >
        <h2
          id={titleId}
          className="text-lg font-bold"
          style={{ color: "var(--rz-ink)" }}
        >
          {title}
        </h2>
        {description && (
          <p
            id={descId}
            className="mt-1.5 text-sm"
            style={{ color: "var(--rz-text-muted)" }}
          >
            {description}
          </p>
        )}
        <div className="mt-5">{children}</div>
      </dialog>
    </>
  );
}

/* ---- Select (styled native <select>) ---- */

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
  badge?: string;
}

export interface SelectProps {
  id?: string;
  label: string;
  value: string;
  onValueChange: (value: string) => void;
  options: SelectOption[];
  placeholder?: string;
  disabled?: boolean;
}

export function Select({
  id,
  label,
  value,
  onValueChange,
  options,
  placeholder,
  disabled = false,
}: SelectProps) {
  const autoId = useId();
  const selectId = id ?? `rz-select-${autoId}`;

  return (
    <div className="flex flex-col gap-1.5">
      <label
        htmlFor={selectId}
        className="text-xs font-semibold"
        style={{ color: "var(--rz-text-secondary)" }}
      >
        {label}
      </label>
      <div className="relative">
        <select
          id={selectId}
          value={value}
          disabled={disabled}
          onChange={(e) => onValueChange(e.target.value)}
          className="rz-input appearance-none pr-9"
          style={{ cursor: disabled ? "not-allowed" : "pointer" }}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((opt) => (
            <option key={opt.value} value={opt.value} disabled={opt.disabled}>
              {opt.badge ? `${opt.label} (${opt.badge})` : opt.label}
            </option>
          ))}
        </select>
        <span
          aria-hidden="true"
          className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2"
          style={{ color: "var(--rz-text-muted)" }}
        >
          <svg
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="m6 9 6 6 6-6" />
          </svg>
        </span>
      </div>
    </div>
  );
}

/* ---- Tabs (ARIA tablist/tab/tabpanel with arrow-key navigation) ---- */

export interface TabItem {
  value: string;
  label: string;
  content: ReactNode;
}

export interface TabsProps {
  defaultValue?: string;
  value?: string;
  onValueChange?: (value: string) => void;
  ariaLabel: string;
  items: TabItem[];
}

export function Tabs({
  defaultValue,
  value,
  onValueChange,
  ariaLabel,
  items,
}: TabsProps) {
  const baseId = useId();
  const [internalValue, setInternalValue] = useState(
    defaultValue ?? items[0]?.value ?? "",
  );
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);

  const activeValue = value !== undefined ? value : internalValue;

  function selectTab(nextValue: string) {
    if (value === undefined) {
      setInternalValue(nextValue);
    }
    onValueChange?.(nextValue);
  }

  function handleKeyDown(e: KeyboardEvent<HTMLButtonElement>, index: number) {
    const count = items.length;
    if (count === 0) {
      return;
    }
    let nextIndex: number | null = null;
    if (e.key === "ArrowRight") {
      nextIndex = (index + 1) % count;
    } else if (e.key === "ArrowLeft") {
      nextIndex = (index - 1 + count) % count;
    } else if (e.key === "Home") {
      nextIndex = 0;
    } else if (e.key === "End") {
      nextIndex = count - 1;
    }
    if (nextIndex !== null) {
      e.preventDefault();
      const target = items[nextIndex];
      if (target) {
        selectTab(target.value);
        tabRefs.current[nextIndex]?.focus();
      }
    }
  }

  return (
    <div className="w-full">
      <div
        role="tablist"
        aria-label={ariaLabel}
        className="flex flex-wrap gap-1.5 rounded-xl p-1"
        style={{
          backgroundColor: "var(--rz-surface-muted)",
          border: "1px solid var(--rz-border)",
        }}
      >
        {items.map((item, idx) => {
          const isActive = item.value === activeValue;
          const tabId = `${baseId}-tab-${item.value}`;
          const panelId = `${baseId}-panel-${item.value}`;
          return (
            <button
              key={item.value}
              ref={(el) => {
                tabRefs.current[idx] = el;
              }}
              id={tabId}
              type="button"
              role="tab"
              aria-selected={isActive}
              aria-controls={panelId}
              tabIndex={isActive ? 0 : -1}
              data-state={isActive ? "active" : "inactive"}
              onClick={() => selectTab(item.value)}
              onKeyDown={(e) => handleKeyDown(e, idx)}
              className="min-h-[40px] flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition-colors"
              style={{
                backgroundColor: isActive ? "var(--rz-surface)" : "transparent",
                color: isActive
                  ? "var(--rz-brand-text)"
                  : "var(--rz-text-secondary)",
                border: isActive
                  ? "1px solid var(--rz-border)"
                  : "1px solid transparent",
              }}
            >
              {item.label}
            </button>
          );
        })}
      </div>
      {items.map((item) => {
        const isActive = item.value === activeValue;
        const tabId = `${baseId}-tab-${item.value}`;
        const panelId = `${baseId}-panel-${item.value}`;
        return (
          <div
            key={item.value}
            id={panelId}
            role="tabpanel"
            aria-labelledby={tabId}
            hidden={!isActive}
            tabIndex={0}
            className="mt-4 outline-none"
          >
            {isActive ? item.content : null}
          </div>
        );
      })}
    </div>
  );
}

/* ---- Tooltip (hover & focus, aria-describedby, Esc closes) ---- */

export interface TooltipProps {
  content: ReactNode;
  children: ReactNode;
}

export function TooltipProvider({ children }: { children: ReactNode }) {
  return <>{children}</>;
}

export function Tooltip({ content, children }: TooltipProps) {
  const [open, setOpen] = useState(false);
  const tooltipId = useId();

  function handleKeyDown(e: KeyboardEvent<HTMLSpanElement>) {
    if (e.key === "Escape" && open) {
      e.stopPropagation();
      setOpen(false);
    }
  }

  const describedChild = isValidElement<{ "aria-describedby"?: string }>(children)
    ? cloneElement(
        children as ReactElement<{ "aria-describedby"?: string }>,
        {
          "aria-describedby": open ? tooltipId : undefined,
        },
      )
    : children;

  return (
    <span
      className="relative inline-flex"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
      onKeyDown={handleKeyDown}
    >
      {describedChild}
      {open && (
        <span
          id={tooltipId}
          role="tooltip"
          className="pointer-events-none absolute bottom-full left-1/2 mb-2 w-max max-w-xs -translate-x-1/2 rounded-lg px-3 py-2 text-xs font-medium shadow-md"
          style={{
            backgroundColor: "var(--rz-banner-bg)",
            color: "var(--rz-banner-text)",
            zIndex: "var(--rz-z-tooltip)",
          }}
        >
          {content}
        </span>
      )}
    </span>
  );
}
