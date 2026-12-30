/**
 * 12 original preset abstract/geometric SVG avatars (no third-party artwork).
 */

import type { ReactNode } from "react";

export interface PresetAvatarSpec {
  id: string;
  label: string;
  bg: string;
  render: () => ReactNode;
}

const PRESET_AVATARS: PresetAvatarSpec[] = [
  {
    id: "avatar-01",
    label: "Purple Orbit",
    bg: "#ede9fe",
    render: () => (
      <>
        <circle cx="24" cy="24" r="10" fill="#6d28d9" />
        <ellipse
          cx="24"
          cy="24"
          rx="18"
          ry="7"
          fill="none"
          stroke="#4c1d95"
          strokeWidth="2.5"
          transform="rotate(-22 24 24)"
        />
      </>
    ),
  },
  {
    id: "avatar-02",
    label: "Teal Prism",
    bg: "#e6f4f4",
    render: () => (
      <>
        <polygon points="24,8 38,34 10,34" fill="#0d6e6e" />
        <polygon points="24,14 32,30 16,30" fill="#5eead4" opacity="0.7" />
      </>
    ),
  },
  {
    id: "avatar-03",
    label: "Rose Arch",
    bg: "#fdecf2",
    render: () => (
      <>
        <path d="M12 36 V22 A12 12 0 0 1 36 22 V36 Z" fill="#9e1b4c" />
        <circle cx="24" cy="22" r="5" fill="#fda4af" />
      </>
    ),
  },
  {
    id: "avatar-04",
    label: "Amber Horizon",
    bg: "#fdf3e4",
    render: () => (
      <>
        <circle cx="24" cy="24" r="12" fill="#d97706" />
        <rect x="6" y="25" width="36" height="4" rx="2" fill="#8a4b08" />
        <rect x="10" y="32" width="28" height="3" rx="1.5" fill="#b45309" opacity="0.7" />
      </>
    ),
  },
  {
    id: "avatar-05",
    label: "Slate Diamond",
    bg: "#e9f2f9",
    render: () => (
      <>
        <rect x="13" y="13" width="22" height="22" rx="4" fill="#145388" transform="rotate(45 24 24)" />
        <circle cx="24" cy="24" r="5" fill="#93c5fd" />
      </>
    ),
  },
  {
    id: "avatar-06",
    label: "Forest Steps",
    bg: "#e8f5ec",
    render: () => (
      <>
        <rect x="9" y="28" width="9" height="10" rx="2" fill="#1b6135" />
        <rect x="19.5" y="20" width="9" height="18" rx="2" fill="#22864a" />
        <rect x="30" y="11" width="9" height="27" rx="2" fill="#154d2a" />
      </>
    ),
  },
  {
    id: "avatar-07",
    label: "Coral Dots",
    bg: "#fbeee9",
    render: () => (
      <>
        <circle cx="17" cy="17" r="7" fill="#9a3818" />
        <circle cx="31" cy="17" r="5" fill="#ea580c" opacity="0.85" />
        <circle cx="17" cy="31" r="5" fill="#ea580c" opacity="0.85" />
        <circle cx="31" cy="31" r="7" fill="#7c2d12" />
      </>
    ),
  },
  {
    id: "avatar-08",
    label: "Indigo Waves",
    bg: "#ebf1f8",
    render: () => (
      <>
        <path d="M6 19 Q15 11 24 19 T42 19" fill="none" stroke="#1e3a5f" strokeWidth="3.5" strokeLinecap="round" />
        <path d="M6 27 Q15 19 24 27 T42 27" fill="none" stroke="#3b82f6" strokeWidth="3.5" strokeLinecap="round" />
        <path d="M6 35 Q15 27 24 35 T42 35" fill="none" stroke="#1e3a5f" strokeWidth="3.5" strokeLinecap="round" />
      </>
    ),
  },
  {
    id: "avatar-09",
    label: "Plum Hexagon",
    bg: "#f5e8ff",
    render: () => (
      <>
        <polygon points="24,7 38,15 38,33 24,41 10,33 10,15" fill="#7e22ce" />
        <polygon points="24,14 32,19 32,29 24,34 16,29 16,19" fill="#d8b4fe" />
      </>
    ),
  },
  {
    id: "avatar-10",
    label: "Cyan Rings",
    bg: "#ecfeff",
    render: () => (
      <>
        <circle cx="24" cy="24" r="15" fill="none" stroke="#0e7490" strokeWidth="3" />
        <circle cx="24" cy="24" r="9" fill="none" stroke="#06b6d4" strokeWidth="3" />
        <circle cx="24" cy="24" r="4" fill="#155e75" />
      </>
    ),
  },
  {
    id: "avatar-11",
    label: "Ochre Split",
    bg: "#fef9c3",
    render: () => (
      <>
        <path d="M24 8 A16 16 0 0 0 24 40 Z" fill="#a16207" />
        <path d="M24 8 A16 16 0 0 1 24 40 Z" fill="#ca8a04" opacity="0.55" />
        <circle cx="24" cy="24" r="4" fill="#713f12" />
      </>
    ),
  },
  {
    id: "avatar-12",
    label: "Berry Cross",
    bg: "#fdf2f8",
    render: () => (
      <>
        <rect x="20" y="9" width="8" height="30" rx="4" fill="#9d174d" />
        <rect x="9" y="20" width="30" height="8" rx="4" fill="#db2777" opacity="0.82" />
      </>
    ),
  },
];

export function Avatar({
  avatarId,
  size = 36,
  className = "",
  decorative = false,
}: {
  avatarId?: string | null;
  size?: number;
  className?: string;
  decorative?: boolean;
}) {
  const spec =
    PRESET_AVATARS.find((a) => a.id === avatarId) ?? PRESET_AVATARS[0]!;
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 48 48"
      role={decorative ? undefined : "img"}
      aria-label={decorative ? undefined : spec.label}
      aria-hidden={decorative ? "true" : undefined}
      className={`shrink-0 rounded-full ${className}`}
      style={{
        backgroundColor: spec.bg,
        border: "1px solid var(--rz-border)",
      }}
    >
      {spec.render()}
    </svg>
  );
}

export function AvatarPicker({
  value,
  onChange,
}: {
  value: string;
  onChange: (avatarId: string) => void;
}) {
  return (
    <fieldset className="space-y-2">
      <legend
        className="text-xs font-semibold"
        style={{ color: "var(--rz-text-secondary)" }}
      >
        Choose an avatar
      </legend>
      <div className="grid grid-cols-6 gap-2 sm:grid-cols-6">
        {PRESET_AVATARS.map((spec) => {
          const selected = value === spec.id;
          return (
            <button
              key={spec.id}
              type="button"
              aria-label={spec.label}
              aria-pressed={selected}
              onClick={() => onChange(spec.id)}
              className="flex min-h-[48px] items-center justify-center rounded-xl p-1 transition-transform"
              style={{
                backgroundColor: selected
                  ? "var(--rz-brand-soft)"
                  : "var(--rz-surface)",
                border: selected
                  ? "2px solid var(--rz-brand)"
                  : "1px solid var(--rz-border)",
              }}
            >
              <Avatar avatarId={spec.id} size={36} />
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
