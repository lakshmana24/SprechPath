import { FormEvent, useState } from "react";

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

      const body = (await res.json().catch(() => ({}))) as {
        display_name?: string;
        detail?: string;
      };

      if (!res.ok) {
        setError(body.detail || `Login failed (HTTP ${res.status}).`);
        return;
      }

      if (body.display_name) {
        onSuccess(body.display_name);
      }
    } catch {
      setError("Network error while signing in. Is the backend running?");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="mt-6 space-y-4" noValidate>
      <div>
        <label
          htmlFor="invite-code"
          className="block text-sm font-medium text-slate-800"
        >
          Invite code
        </label>
        <input
          id="invite-code"
          name="inviteCode"
          type="password"
          autoComplete="one-time-code"
          required
          value={inviteCode}
          onChange={(e) => setInviteCode(e.target.value)}
          placeholder="Enter invite code"
          className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 shadow-sm focus:border-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400"
        />
      </div>

      <div>
        <label
          htmlFor="display-name"
          className="block text-sm font-medium text-slate-800"
        >
          Display name
        </label>
        <input
          id="display-name"
          name="displayName"
          type="text"
          maxLength={40}
          autoComplete="name"
          required
          value={displayName}
          onChange={(e) => setDisplayName(e.target.value)}
          placeholder="e.g. Anna"
          className="mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-slate-900 shadow-sm focus:border-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400"
        />
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-lg border border-rose-300 bg-rose-50 px-3 py-2 text-sm text-rose-800"
        >
          {error}
        </div>
      )}

      <button
        type="submit"
        disabled={submitting}
        className="w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
      >
        {submitting ? "Signing in..." : "Continue"}
      </button>
    </form>
  );
}
