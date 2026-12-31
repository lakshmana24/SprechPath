// Draft for owner review
import { useEffect, useState, type FormEvent } from "react";
import {
  applyTheme,
  getStoredThemeMode,
  saveAndApplyTheme,
  type ThemeMode,
} from "../lib/theme";
import type { CatalogFile } from "../lib/ws";
import type { AuthUserSummary } from "./Login";
import {
  AvatarPicker,
  Badge,
  Button,
  Card,
  ErrorState,
  Input,
  PageHeader,
  Select,
} from "./ui";

const OSS_COMPONENTS = [
  { name: "React & React DOM", licence: "MIT", role: "Frontend UI" },
  {
    name: "Radix UI Primitives & Fontsource",
    licence: "MIT / OFL-1.1",
    role: "Accessible UI primitives & self-hosted wordmark fonts",
  },
  { name: "Vite & TypeScript", licence: "MIT / Apache-2.0", role: "Build & types" },
  { name: "Tailwind CSS", licence: "MIT", role: "Utility styling" },
  {
    name: "Vitest, Playwright & Axe",
    licence: "MIT / Apache-2.0 / MPL-2.0",
    role: "Testing & accessibility",
  },
  {
    name: "@ricky0123/vad-web & ONNX Runtime Web",
    licence: "ISC / MIT",
    role: "In-browser voice activity detection",
  },
  {
    name: "FastAPI, Uvicorn & Pydantic",
    licence: "MIT",
    role: "Backend API & validation",
  },
  {
    name: "SQLAlchemy & Alembic",
    licence: "MIT",
    role: "Database persistence & migrations",
  },
  {
    name: "argon2-cffi",
    licence: "MIT",
    role: "Password hashing (Argon2id)",
  },
  {
    name: "Piper TTS",
    licence: "MIT",
    role: "Optional local speech synthesis",
  },
];

const COMMON_TIMEZONES = [
  "UTC",
  "Asia/Kolkata",
  "Europe/Berlin",
  "Europe/London",
  "Europe/Paris",
  "America/New_York",
  "America/Chicago",
  "America/Denver",
  "America/Los_Angeles",
  "Asia/Tokyo",
  "Asia/Singapore",
  "Australia/Sydney",
];

function getTimezoneOptions(current: string) {
  const browserTz =
    typeof Intl !== "undefined"
      ? Intl.DateTimeFormat().resolvedOptions().timeZone
      : "UTC";
  const all = Array.from(new Set([current, browserTz, ...COMMON_TIMEZONES].filter(Boolean)));
  return all.map((tz) => ({ value: tz, label: tz }));
}

export function PreferencesPage({
  authUser,
  onUserUpdated,
  onBack,
}: {
  authUser: AuthUserSummary | null;
  onUserUpdated: (user: AuthUserSummary) => void;
  onBack: () => void;
}) {
  const [themeMode, setThemeMode] = useState<ThemeMode>(() => getStoredThemeMode());
  const [timezone, setTimezone] = useState<string>(authUser?.timezone || "UTC");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (authUser?.timezone) {
      setTimezone(authUser.timezone);
    }
  }, [authUser?.timezone]);

  function handleThemeChange(next: ThemeMode) {
    setThemeMode(next);
    saveAndApplyTheme(next);
    if (next === "system") {
      applyTheme("system");
    }
  }

  async function handleSaveTimezone() {
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      const res = await fetch("/api/user/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ timezone }),
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || "Could not save preferences.");
      }
      const updated = (await res.json()) as AuthUserSummary;
      onUserUpdated(updated);
      setSavedMsg("Timezone saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save preferences.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="rz-enter mx-auto max-w-2xl space-y-6">
      <PageHeader
        badge="Preferences"
        title="Preferences"
        description="Choose your appearance theme and saved timezone."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back to Home
          </Button>
        }
      />

      <Card className="space-y-4">
        <div>
          <h2 className="text-sm font-bold" style={{ color: "var(--rz-ink)" }}>
            Theme
          </h2>
          <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
            System matches your device setting by default.
          </p>
        </div>
        <div role="group" aria-label="Theme preference" className="grid grid-cols-3 gap-2">
          {(
            [
              { value: "light", label: "Light" },
              { value: "dark", label: "Dark" },
              { value: "system", label: "System" },
            ] as const
          ).map((opt) => (
            <button
              key={opt.value}
              type="button"
              aria-pressed={themeMode === opt.value}
              onClick={() => handleThemeChange(opt.value)}
              className={`rz-btn rz-btn-sm ${
                themeMode === opt.value ? "rz-btn-primary" : "rz-btn-secondary"
              }`}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </Card>

      <Card className="space-y-4">
        <Select
          label="Timezone"
          value={timezone}
          onValueChange={setTimezone}
          options={getTimezoneOptions(timezone)}
        />
        {error && <ErrorState message={error} />}
        {savedMsg && (
          <p className="text-xs font-semibold" style={{ color: "var(--rz-success)" }}>
            {savedMsg}
          </p>
        )}
        <div>
          <Button
            variant="primary"
            size="sm"
            disabled={saving}
            onClick={() => void handleSaveTimezone()}
          >
            {saving ? "Saving..." : "Save timezone"}
          </Button>
        </div>
      </Card>
    </div>
  );
}

export function ProfilePage({
  authUser,
  catalog,
  enrolledIds,
  activeProfileId,
  onUserUpdated,
  onExamsUpdated,
  onBack,
}: {
  authUser: AuthUserSummary | null;
  catalog: CatalogFile | null;
  enrolledIds: string[];
  activeProfileId: string;
  onUserUpdated: (user: AuthUserSummary) => void;
  onExamsUpdated: (ids: string[], nextActiveId?: string) => void;
  onBack: () => void;
}) {
  const [displayName, setDisplayName] = useState(authUser?.display_name || "");
  const [avatarId, setAvatarId] = useState(authUser?.avatar_id || "avatar-01");
  const [timezone, setTimezone] = useState(authUser?.timezone || "UTC");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!authUser) {
      return;
    }
    setDisplayName(authUser.display_name || "");
    setAvatarId(authUser.avatar_id || "avatar-01");
    setTimezone(authUser.timezone || "UTC");
  }, [authUser]);

  const flatProfiles =
    catalog?.languages.flatMap((lang) =>
      lang.exams.flatMap((exam) =>
        exam.levels.map((lvl) => ({
          profileId: lvl.profile_id,
          label: `${lang.name} · ${exam.name} · ${lvl.name}`,
          available: lvl.available,
        })),
      ),
    ) ?? [];

  async function handleSaveProfile(e: FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      const res = await fetch("/api/user/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          display_name: displayName.trim(),
          avatar_id: avatarId,
          timezone,
        }),
      });
      if (!res.ok) {
        const body = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(body.detail || "Could not update profile.");
      }
      const updated = (await res.json()) as AuthUserSummary;
      onUserUpdated(updated);
      setSavedMsg("Profile updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update profile.");
    } finally {
      setSaving(false);
    }
  }

  async function handleEnroll(profileId: string) {
    const res = await fetch("/api/user/exams", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ profile_id: profileId, set_active: false }),
    });
    if (res.ok) {
      const data = (await res.json()) as {
        active_profile_id: string;
        exams: { profile_id: string }[];
      };
      onExamsUpdated(
        data.exams.map((x) => x.profile_id),
        data.active_profile_id,
      );
    }
  }

  async function handleRemove(profileId: string) {
    const res = await fetch(`/api/user/exams/${encodeURIComponent(profileId)}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (res.ok) {
      const data = (await res.json()) as {
        active_profile_id: string;
        exams: { profile_id: string }[];
      };
      onExamsUpdated(
        data.exams.map((x) => x.profile_id),
        data.active_profile_id,
      );
    }
  }

  async function handleSetActive(profileId: string) {
    const res = await fetch("/api/user/exams/active", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "include",
      body: JSON.stringify({ profile_id: profileId, set_active: true }),
    });
    if (res.ok) {
      const data = (await res.json()) as {
        active_profile_id: string;
        exams: { profile_id: string }[];
      };
      onExamsUpdated(
        data.exams.map((x) => x.profile_id),
        data.active_profile_id,
      );
    }
  }

  return (
    <div className="rz-enter mx-auto max-w-3xl space-y-6">
      <PageHeader
        badge="Profile"
        title="Your Profile"
        description="Update your display name, avatar, timezone, and enrolled exams."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back to Home
          </Button>
        }
      />

      <Card>
        <form onSubmit={(e) => void handleSaveProfile(e)} className="space-y-5">
          <Input
            label="Display name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            required
          />
          <AvatarPicker value={avatarId} onChange={setAvatarId} />
          <Select
            label="Timezone"
            value={timezone}
            onValueChange={setTimezone}
            options={getTimezoneOptions(timezone)}
          />
          {error && <ErrorState message={error} />}
          {savedMsg && (
            <p className="text-xs font-semibold" style={{ color: "var(--rz-success)" }}>
              {savedMsg}
            </p>
          )}
          <Button type="submit" variant="primary" disabled={saving}>
            {saving ? "Saving..." : "Save profile"}
          </Button>
        </form>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
          Enrolled exams
        </h2>
        <div className="space-y-2">
          {flatProfiles.map((item) => {
            const isEnrolled = enrolledIds.includes(item.profileId);
            const isActive = activeProfileId === item.profileId;
            return (
              <div
                key={item.profileId}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3.5 py-2.5 text-sm"
                style={{
                  backgroundColor: item.available
                    ? "var(--rz-surface-subtle)"
                    : "var(--rz-surface-muted)",
                  borderColor: "var(--rz-border)",
                }}
              >
                <span
                  style={{
                    color: item.available
                      ? "var(--rz-ink)"
                      : "var(--rz-text-secondary)",
                  }}
                >
                  {item.label}
                </span>
                <div className="flex flex-wrap items-center gap-2">
                  {!item.available ? (
                    <Badge tone="neutral">Coming soon</Badge>
                  ) : isEnrolled ? (
                    <>
                      {isActive ? (
                        <Badge tone="brand">Active</Badge>
                      ) : (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => void handleSetActive(item.profileId)}
                        >
                          Set active
                        </Button>
                      )}
                      {enrolledIds.length > 1 && (
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => void handleRemove(item.profileId)}
                        >
                          Remove
                        </Button>
                      )}
                    </>
                  ) : (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => void handleEnroll(item.profileId)}
                    >
                      Add
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
}

export function PrivacyPage({ onBack }: { onBack: () => void }) {
  return (
    <div className="rz-enter mx-auto max-w-3xl space-y-6">
      <PageHeader
        badge="Privacy"
        title="Privacy Notice"
        description="Plain-language summary of what Rumzhi stores and what it does not store."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back
          </Button>
        }
      />
      <Card>
        <div
          className="grid grid-cols-1 gap-6 text-sm sm:grid-cols-2"
          style={{ color: "var(--rz-text-secondary)" }}
        >
          <section className="space-y-2">
            <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
              What is stored
            </h2>
            <ul className="list-disc space-y-1 pl-5">
              <li>Username</li>
              <li>Display name</li>
              <li>Avatar choice</li>
              <li>Timezone</li>
              <li>Hashed password (Argon2id)</li>
              <li>Answers and scores</li>
              <li>Speaking transcripts and feedback</li>
              <li>Preferences</li>
            </ul>
          </section>
          <section className="space-y-2">
            <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
              What is not stored
            </h2>
            <ul className="list-disc space-y-1 pl-5">
              <li>Raw audio recordings</li>
              <li>Email addresses</li>
              <li>Third-party analytics</li>
              <li>Ads</li>
            </ul>
          </section>
        </div>
      </Card>
    </div>
  );
}

export function LicencesPage({ onBack }: { onBack: () => void }) {
  return (
    <div className="rz-enter mx-auto max-w-3xl space-y-6">
      <PageHeader
        badge="Licences"
        title="Open-Source Licences"
        description="Open-source components used by Rumzhi."
        actions={
          <Button variant="secondary" size="sm" onClick={onBack}>
            Back
          </Button>
        }
      />
      <Card>
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {OSS_COMPONENTS.map((comp) => (
            <li
              key={comp.name}
              className="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs"
              style={{
                backgroundColor: "var(--rz-surface-subtle)",
                borderColor: "var(--rz-border)",
              }}
            >
              <div>
                <p className="font-semibold" style={{ color: "var(--rz-ink)" }}>
                  {comp.name}
                </p>
                <p style={{ color: "var(--rz-text-muted)" }}>{comp.role}</p>
              </div>
              <Badge tone="neutral">{comp.licence}</Badge>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
