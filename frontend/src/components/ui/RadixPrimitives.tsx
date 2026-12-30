/**
 * Accessible UI primitives backed by Radix UI (@radix-ui/react-dialog,
 * @radix-ui/react-select, @radix-ui/react-tabs, @radix-ui/react-tooltip).
 * Exported component API matches the rest of Rumzhi's UI kit.
 */

import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as DropdownMenuPrimitive from "@radix-ui/react-dropdown-menu";
import * as SelectPrimitive from "@radix-ui/react-select";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import * as TooltipPrimitive from "@radix-ui/react-tooltip";
import { useId, type ReactNode } from "react";

/* ---- Dialog (@radix-ui/react-dialog) ---- */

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
  return (
    <DialogPrimitive.Root open={open} onOpenChange={onOpenChange}>
      {trigger && (
        <DialogPrimitive.Trigger asChild>{trigger}</DialogPrimitive.Trigger>
      )}
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay
          className="rz-dialog-overlay fixed inset-0"
          style={{
            backgroundColor: "var(--rz-backdrop)",
            zIndex: "var(--rz-z-dialog)",
          }}
        />
        <DialogPrimitive.Content
          className="rz-card rz-dialog fixed left-1/2 top-1/2 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 p-6 outline-none"
          style={{
            backgroundColor: "var(--rz-surface)",
            color: "var(--rz-ink)",
            borderColor: "var(--rz-border)",
            zIndex: "calc(var(--rz-z-dialog) + 1)",
          }}
          aria-describedby={description ? undefined : undefined}
        >
          <DialogPrimitive.Title
            className="text-lg font-bold"
            style={{ color: "var(--rz-ink)" }}
          >
            {title}
          </DialogPrimitive.Title>
          {description && (
            <DialogPrimitive.Description
              className="mt-1.5 text-sm"
              style={{ color: "var(--rz-text-muted)" }}
            >
              {description}
            </DialogPrimitive.Description>
          )}
          <div className="mt-5">{children}</div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}

/* ---- Select (@radix-ui/react-select) ---- */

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
      <SelectPrimitive.Root
        value={value || undefined}
        onValueChange={onValueChange}
        disabled={disabled}
      >
        <SelectPrimitive.Trigger
          id={selectId}
          className="rz-input rz-select-trigger w-full text-left"
          style={{ cursor: disabled ? "not-allowed" : "pointer" }}
        >
          <span className="min-w-0 flex-1 truncate">
            <SelectPrimitive.Value placeholder={placeholder ?? "Select..."} />
          </span>
          <SelectPrimitive.Icon
            asChild
            style={{ color: "var(--rz-text-muted)" }}
          >
            <svg
              aria-hidden="true"
              className="shrink-0"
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
          </SelectPrimitive.Icon>
        </SelectPrimitive.Trigger>
        <SelectPrimitive.Portal>
          <SelectPrimitive.Content
            position="popper"
            sideOffset={6}
            className="rz-card rz-select-content overflow-hidden"
            style={{
              backgroundColor: "var(--rz-surface)",
              color: "var(--rz-ink)",
              borderColor: "var(--rz-border)",
              boxShadow: "var(--rz-shadow-lg)",
              zIndex: "calc(var(--rz-z-dialog) + 10)",
              minWidth: "var(--radix-select-trigger-width)",
              maxHeight: "var(--radix-select-content-available-height)",
            }}
          >
            <SelectPrimitive.Viewport className="p-1.5">
              {options
                .filter((opt) => opt.value !== "")
                .map((opt) => (
                  <SelectPrimitive.Item
                    key={opt.value}
                    value={opt.value}
                    disabled={opt.disabled}
                    className="rz-select-item relative flex min-h-[44px] select-none items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm outline-none"
                  >
                    <SelectPrimitive.ItemText>
                      {opt.badge ? `${opt.label} (${opt.badge})` : opt.label}
                    </SelectPrimitive.ItemText>
                    <SelectPrimitive.ItemIndicator
                      aria-hidden="true"
                      className="ml-auto shrink-0 text-xs font-bold"
                      style={{ color: "var(--rz-brand-text)" }}
                    >
                      ✓
                    </SelectPrimitive.ItemIndicator>
                  </SelectPrimitive.Item>
                ))}
            </SelectPrimitive.Viewport>
          </SelectPrimitive.Content>
        </SelectPrimitive.Portal>
      </SelectPrimitive.Root>
    </div>
  );
}

/* ---- Tabs (@radix-ui/react-tabs) ---- */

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
  return (
    <TabsPrimitive.Root
      defaultValue={defaultValue ?? items[0]?.value}
      value={value}
      onValueChange={onValueChange}
      className="w-full"
    >
      <TabsPrimitive.List
        aria-label={ariaLabel}
        className="flex flex-wrap gap-1.5 rounded-xl p-1"
        style={{
          backgroundColor: "var(--rz-surface-muted)",
          border: "1px solid var(--rz-border)",
        }}
      >
        {items.map((item) => (
          <TabsPrimitive.Trigger
            key={item.value}
            value={item.value}
            className="rz-tabs-trigger min-h-[44px] flex-1 rounded-lg px-3 py-2 text-xs font-semibold transition-colors"
          >
            {item.label}
          </TabsPrimitive.Trigger>
        ))}
      </TabsPrimitive.List>
      {items.map((item) => (
        <TabsPrimitive.Content
          key={item.value}
          value={item.value}
          className="mt-4 outline-none"
        >
          {item.content}
        </TabsPrimitive.Content>
      ))}
    </TabsPrimitive.Root>
  );
}

/* ---- Tooltip (@radix-ui/react-tooltip) ---- */

export interface TooltipProps {
  content: ReactNode;
  children: ReactNode;
}

export function TooltipProvider({ children }: { children: ReactNode }) {
  return (
    <TooltipPrimitive.Provider delayDuration={200}>
      {children}
    </TooltipPrimitive.Provider>
  );
}

export function Tooltip({ content, children }: TooltipProps) {
  return (
    <TooltipPrimitive.Root>
      <TooltipPrimitive.Trigger asChild>{children}</TooltipPrimitive.Trigger>
      <TooltipPrimitive.Portal>
        <TooltipPrimitive.Content
          sideOffset={6}
          className="max-w-xs rounded-lg px-3 py-2 text-xs font-medium shadow-md"
          style={{
            backgroundColor: "var(--rz-banner-bg)",
            color: "var(--rz-banner-text)",
            zIndex: "var(--rz-z-tooltip)",
          }}
        >
          {content}
          <TooltipPrimitive.Arrow style={{ fill: "var(--rz-banner-bg)" }} />
        </TooltipPrimitive.Content>
      </TooltipPrimitive.Portal>
    </TooltipPrimitive.Root>
  );
}

/* ---- DropdownMenu (@radix-ui/react-dropdown-menu) ---- */

export interface DropdownMenuProps {
  trigger: ReactNode;
  children: ReactNode;
  align?: "start" | "center" | "end";
}

export function DropdownMenu({
  trigger,
  children,
  align = "end",
}: DropdownMenuProps) {
  return (
    <DropdownMenuPrimitive.Root>
      <DropdownMenuPrimitive.Trigger asChild>
        {trigger}
      </DropdownMenuPrimitive.Trigger>
      <DropdownMenuPrimitive.Portal>
        <DropdownMenuPrimitive.Content
          align={align}
          sideOffset={8}
          className="rz-dropdown-content min-w-[220px] rounded-xl border p-1.5 outline-none"
          style={{
            backgroundColor: "var(--rz-surface)",
            color: "var(--rz-ink)",
            borderColor: "var(--rz-border)",
            boxShadow: "var(--rz-shadow-lg)",
            zIndex: "calc(var(--rz-z-dialog) + 10)",
          }}
        >
          {children}
        </DropdownMenuPrimitive.Content>
      </DropdownMenuPrimitive.Portal>
    </DropdownMenuPrimitive.Root>
  );
}

export interface DropdownMenuItemProps {
  children: ReactNode;
  onSelect: () => void;
  disabled?: boolean;
  danger?: boolean;
}

export function DropdownMenuItem({
  children,
  onSelect,
  disabled = false,
  danger = false,
}: DropdownMenuItemProps) {
  return (
    <DropdownMenuPrimitive.Item
      disabled={disabled}
      onSelect={onSelect}
      className={`rz-dropdown-item flex min-h-[40px] cursor-pointer select-none items-center justify-between gap-2 rounded-lg px-3 py-2 text-sm font-medium outline-none ${
        danger ? "rz-dropdown-item-danger" : ""
      }`}
    >
      {children}
    </DropdownMenuPrimitive.Item>
  );
}

export function DropdownMenuLabel({ children }: { children: ReactNode }) {
  return (
    <DropdownMenuPrimitive.Label
      className="px-3 py-2 text-xs font-semibold"
      style={{ color: "var(--rz-text-secondary)" }}
    >
      {children}
    </DropdownMenuPrimitive.Label>
  );
}

export function DropdownMenuSeparator() {
  return (
    <DropdownMenuPrimitive.Separator
      className="my-1 h-px"
      style={{ backgroundColor: "var(--rz-border)" }}
    />
  );
}
