import { type FormEvent, useEffect, useState } from "react";
import type { CatalogFile } from "../lib/ws";
import { AvatarPicker } from "./ui/Avatar";
import { Badge, Button, ErrorState, Input } from "./ui";

export interface AuthUserSummary {
  id: string | null;
  username: string | null;
  display_name: string;
  avatar_id: string;
  timezone: string;
  role: string;
  terms_version_accepted: string | null;
  terms_version_current?: string;
  needs_terms_acceptance?: boolean;
}

interface LoginProps {
  catalog: CatalogFile | null;
  onSuccess: (user: AuthUserSummary, activeProfileId?: string) => void;
  onOpenTerms: () => void;
}

export function Login({ catalog, onSuccess, onOpenTerms }: LoginProps) {
  const [mode, setMode] = useState<"login" | "register">("login");

  // Login fields
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");

  // Registration + first-time onboarding fields
  const [regCode, setRegCode] = useState("");
  const [regUsername, setRegUsername] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [regConfirm, setRegConfirm] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [avatarId, setAvatarId] = useState("avatar-01");
  const [enrolled, setEnrolled] = useState<string[]>(() =>
    catalog?.default_profile_id ? [catalog.default_profile_id] : [],
  );
  const [activeProfileId, setActiveProfileId] = useState<string>(
    catalog?.default_profile_id ?? "",
  );
  const [acceptedTerms, setAcceptedTerms] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (catalog && enrolled.length === 0) {
      setEnrolled([catalog.default_profile_id]);
      setActiveProfileId(catalog.default_profile_id);
    }
  }, [catalog, enrolled.length]);

  const browserTimezone = (() => {
    try {
      return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    } catch {
      return "UTC";
    }
  })();

  function toggleEnrolled(profileId: string) {
    setEnrolled((prev) => {
      if (prev.includes(profileId)) {
        if (prev.length === 1) return prev;
        const next = prev.filter((id) => id !== profileId);
        if (activeProfileId === profileId) {
          setActiveProfileId(next[0] ?? "");
        }
        return next;
      }
      if (!activeProfileId) {
        setActiveProfileId(profileId);
      }
      return [...prev, profileId];
    });
  }

  async function handleLoginSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!username.trim() || !password) {
      setError("Please enter your username and password.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          username: username.trim(),
          password,
        }),
      });
      if (!res.ok) {
        let message = "Invalid username or password.";
        try {
          const body = (await res.json()) as { detail?: string };
          if (body.detail) message = body.detail;
        } catch {
          // Keep generic error.
        }
        setError(message);
        return;
      }
      const user = (await res.json()) as AuthUserSummary;
      onSuccess(user);
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRegisterSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!regCode.trim() || !regUsername.trim() || !displayName.trim()) {
      setError("Please fill in your registration code, username, and display name.");
      return;
    }
    if (regPassword.length < 10 || regPassword.length > 128) {
      setError("Password must be between 10 and 128 characters.");
      return;
    }
    if (regPassword !== regConfirm) {
      setError("Passwords do not match.");
      return;
    }
    if (!acceptedTerms) {
      setError("Please confirm that you are 18 or older and agree to the Terms.");
      return;
    }
    if (enrolled.length === 0) {
      setError("Please select at least one exam profile.");
      return;
    }

    setSubmitting(true);
    try {
      const chosenActive = enrolled.includes(activeProfileId)
        ? activeProfileId
        : enrolled[0]!;
      const res = await fetch("/api/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          registration_code: regCode.trim(),
          username: regUsername.trim(),
          password: regPassword,
          password_confirm: regConfirm,
          display_name: displayName.trim(),
          avatar_id: avatarId,
          enrolled_profiles: enrolled,
          active_profile_id: chosenActive,
          accepted_terms_and_age: acceptedTerms,
          timezone: browserTimezone,
        }),
      });
      if (!res.ok) {
        let message = "Registration failed. Please check your details.";
        try {
          const body = (await res.json()) as { detail?: string };
          if (body.detail) message = body.detail;
        } catch {
          // Keep generic error.
        }
        setError(message);
        return;
      }
      const user = (await res.json()) as AuthUserSummary;
      onSuccess(user, chosenActive);
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  if (mode === "register") {
    const flatProfiles = catalog
      ? catalog.languages.flatMap((lang) =>
          lang.exams.flatMap((exam) =>
            exam.levels.map((level) => ({
              profileId: level.profile_id,
              available: level.available,
              label: `${lang.name} · ${exam.name} · ${level.name}`,
            })),
          ),
        )
      : [];

    return (
      <form
        onSubmit={(e) => void handleRegisterSubmit(e)}
        className="mt-6 space-y-5 rounded-xl border p-5 sm:p-6"
        style={{
          backgroundColor: "var(--rz-surface-subtle)",
          borderColor: "var(--rz-border)",
        }}
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-bold" style={{ color: "var(--rz-ink)" }}>
              Create your account
            </h2>
            <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
              One-time setup. Your browser timezone ({browserTimezone}) is saved automatically.
            </p>
          </div>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => {
              setError(null);
              setMode("login");
            }}
          >
            Back to sign in
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <Input
            label="Registration code"
            type="password"
            autoComplete="off"
            value={regCode}
            onChange={(e) => setRegCode(e.target.value)}
            placeholder="Enter registration code"
            required
          />
          <Input
            label="Display name"
            type="text"
            maxLength={40}
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="How we greet you"
            required
          />
          <Input
            label="Username"
            type="text"
            autoComplete="username"
            maxLength={32}
            value={regUsername}
            onChange={(e) => setRegUsername(e.target.value)}
            placeholder="3–32 characters"
            required
          />
          <div className="hidden sm:block" />
          <Input
            label="Password (10–128 characters)"
            type="password"
            autoComplete="new-password"
            minLength={10}
            maxLength={128}
            value={regPassword}
            onChange={(e) => setRegPassword(e.target.value)}
            placeholder="Choose a passphrase"
            required
          />
          <Input
            label="Confirm password"
            type="password"
            autoComplete="new-password"
            minLength={10}
            maxLength={128}
            value={regConfirm}
            onChange={(e) => setRegConfirm(e.target.value)}
            placeholder="Repeat your password"
            required
          />
        </div>

        <AvatarPicker value={avatarId} onChange={setAvatarId} />

        {flatProfiles.length > 0 && (
          <fieldset className="space-y-2">
            <legend
              className="text-xs font-semibold"
              style={{ color: "var(--rz-text-secondary)" }}
            >
              Exams to enrol in (select one active)
            </legend>
            <div className="space-y-2">
              {flatProfiles.map((item) => {
                const checked = enrolled.includes(item.profileId);
                return (
                  <div
                    key={item.profileId}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border px-3 py-2.5 text-sm"
                    style={{
                      backgroundColor: item.available
                        ? "var(--rz-surface)"
                        : "var(--rz-surface-muted)",
                      borderColor: "var(--rz-border)",
                    }}
                  >
                    <label
                      className={`flex items-center gap-2.5 ${
                        item.available ? "cursor-pointer" : "cursor-not-allowed"
                      }`}
                    >
                      <input
                        type="checkbox"
                        disabled={!item.available}
                        checked={checked}
                        onChange={() => toggleEnrolled(item.profileId)}
                        style={{ accentColor: "var(--rz-brand)" }}
                      />
                      <span
                        style={{
                          color: item.available
                            ? "var(--rz-ink)"
                            : "var(--rz-text-secondary)",
                        }}
                      >
                        {item.label}
                      </span>
                    </label>
                    {!item.available ? (
                      <Badge tone="neutral">Coming soon</Badge>
                    ) : (
                      checked && (
                        <label
                          className="flex cursor-pointer items-center gap-1.5 text-xs font-semibold"
                          style={{ color: "var(--rz-brand-text)" }}
                        >
                          <input
                            type="radio"
                            name="active-profile"
                            checked={activeProfileId === item.profileId}
                            onChange={() => setActiveProfileId(item.profileId)}
                            style={{ accentColor: "var(--rz-brand)" }}
                          />
                          Active
                        </label>
                      )
                    )}
                  </div>
                );
              })}
            </div>
          </fieldset>
        )}

        <label
          className="flex cursor-pointer items-start gap-2.5 text-sm"
          style={{ color: "var(--rz-ink)" }}
        >
          <input
            type="checkbox"
            checked={acceptedTerms}
            onChange={(e) => setAcceptedTerms(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded"
            style={{ accentColor: "var(--rz-brand)" }}
          />
          <span>
            I am 18 or older and agree to the{" "}
            <a
              href="/terms"
              onClick={(e) => {
                e.preventDefault();
                onOpenTerms();
              }}
              className="underline"
              style={{ color: "var(--rz-brand-text)" }}
            >
              Terms
            </a>
            .
          </span>
        </label>

        {error && <ErrorState title="Could not create account" message={error} />}

        <Button
          type="submit"
          variant="primary"
          disabled={submitting}
          className="w-full"
        >
          {submitting ? "Creating account..." : "Create account & start"}
        </Button>
      </form>
    );
  }

  return (
    <form
      onSubmit={(e) => void handleLoginSubmit(e)}
      className="mt-6 space-y-4 rounded-xl border p-5 sm:p-6"
      style={{
        backgroundColor: "var(--rz-surface-subtle)",
        borderColor: "var(--rz-border)",
      }}
    >
      <div>
        <h2 className="text-lg font-bold" style={{ color: "var(--rz-ink)" }}>
          Sign in
        </h2>
        <p className="mt-1 text-sm" style={{ color: "var(--rz-text-muted)" }}>
          Enter your username and password to continue practising.
        </p>
      </div>

      <Input
        label="Username"
        type="text"
        autoComplete="username"
        maxLength={32}
        value={username}
        onChange={(e) => setUsername(e.target.value)}
        placeholder="Your username"
        required
      />

      <Input
        label="Password"
        type="password"
        autoComplete="current-password"
        maxLength={128}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        placeholder="Your password"
        required
      />

      {error && <ErrorState title="Sign-in failed" message={error} />}

      <Button
        type="submit"
        variant="primary"
        disabled={submitting}
        className="w-full"
      >
        {submitting ? "Signing in..." : "Sign in"}
      </Button>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs">
        <span style={{ color: "var(--rz-text-muted)" }}>
          Forgot your password? Ask the owner to reset it.
        </span>
        <button
          type="button"
          onClick={() => {
            setError(null);
            setMode("register");
          }}
          className="font-semibold underline"
          style={{ color: "var(--rz-brand-text)" }}
        >
          Create account
        </button>
      </div>
    </form>
  );
}
