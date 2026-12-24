import { FormEvent, useState } from "react";
import { Button, ErrorState, Input } from "./ui";

interface LoginProps {
  onSuccess: (displayName: string) => void;
}

export function Login({ onSuccess }: LoginProps) {
  const [inviteCode, setInviteCode] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    const trimmedName = displayName.trim();
    const trimmedCode = inviteCode.trim();
    if (!trimmedCode || !trimmedName) {
      setError("Please enter both an invite code and your display name.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({
          invite_code: trimmedCode,
          display_name: trimmedName,
        }),
      });

      if (!res.ok) {
        let message = `Sign-in failed (HTTP ${res.status}).`;
        try {
          const data = (await res.json()) as { detail?: string };
          if (data.detail) {
            message = data.detail;
          }
        } catch {
          // Keep fallback error text.
        }
        setError(message);
        return;
      }

      const data = (await res.json()) as { display_name: string };
      onSuccess(data.display_name);
    } catch {
      setError("Could not reach the server. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form
      onSubmit={(e) => void handleSubmit(e)}
      className="mt-6 space-y-4 rounded-xl border p-5 sm:p-6"
      style={{
        backgroundColor: "var(--rz-surface-subtle)",
        borderColor: "var(--rz-border)",
      }}
    >
      <div>
        <h2
          className="text-lg font-bold"
          style={{ color: "var(--rz-ink)" }}
        >
          Sign in with invite code
        </h2>
        <p
          className="mt-1 text-sm"
          style={{ color: "var(--rz-text-muted)" }}
        >
          Enter your invite code and a display name to begin practising.
        </p>
      </div>

      <Input
        label="Invite code"
        type="password"
        autoComplete="off"
        value={inviteCode}
        onChange={(e) => setInviteCode(e.target.value)}
        placeholder="Enter invite code"
        required
      />

      <Input
        label="Display name"
        type="text"
        maxLength={40}
        value={displayName}
        onChange={(e) => setDisplayName(e.target.value)}
        placeholder="e.g. Anna"
        required
      />

      {error && <ErrorState title="Sign-in failed" message={error} />}

      <Button
        type="submit"
        variant="primary"
        disabled={submitting}
        className="w-full"
      >
        {submitting ? "Signing in..." : "Continue"}
      </Button>
    </form>
  );
}
