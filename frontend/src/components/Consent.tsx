import { FormEvent, useState } from "react";

interface ConsentProps {
  displayName: string;
  onAccept: () => void;
}

export function Consent({ displayName, onAccept }: ConsentProps) {
  const [confirmedAdult, setConfirmedAdult] = useState(false);
  const [confirmedNotice, setConfirmedNotice] = useState(false);

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (confirmedAdult && confirmedNotice) {
      onAccept();
    }
  }

  return (
    <section
      aria-labelledby="consent-heading"
      className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-6"
    >
      <h2 id="consent-heading" className="text-lg font-semibold text-slate-900">
        Privacy &amp; Exam Notice
      </h2>
      <p className="mt-2 text-sm text-slate-700">
        Welcome, <span className="font-semibold">{displayName}</span>. Before
        starting a Full A2 Mock Exam or practising Lesen, Hören, Schreiben, or
        Sprechen individually, please review how SprechPath handles your data:
      </p>

      <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-slate-700">
        <li>
          <strong>Adults (18+) only:</strong> This practice suite is intended for
          adult learners.
        </li>
        <li>
          <strong>No raw audio stored:</strong> SprechPath never saves user
          audio recordings; written answers, mistake-bank items, transcripts,
          and practice reports are kept so you can track progress and learn from
          mistakes.
        </li>
        <li>
          <strong>Speech processing:</strong> In voice mode, the live on-screen
          preview uses your browser&apos;s speech recognition service (in Chrome
          and Edge this may send audio to the browser vendor), and finalized
          audio utterances are sent to Groq for transcription.
        </li>
        <li>
          <strong>Practice estimate only:</strong> All feedback is a practice
          estimate, not an official exam result, and SprechPath is not
          affiliated with the Goethe-Institut or telc.
        </li>
      </ul>

      <form onSubmit={handleSubmit} className="mt-5 space-y-3">
        <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 text-sm text-slate-800">
          <input
            type="checkbox"
            checked={confirmedAdult}
            onChange={(e) => setConfirmedAdult(e.target.checked)}
            className="h-4 w-4 shrink-0 rounded border-slate-300 text-slate-900 focus:ring-2 focus:ring-slate-500"
          />
          <span>I confirm that I am 18 years of age or older.</span>
        </label>

        <label className="flex min-h-[44px] cursor-pointer items-center gap-2.5 text-sm text-slate-800">
          <input
            type="checkbox"
            checked={confirmedNotice}
            onChange={(e) => setConfirmedNotice(e.target.checked)}
            className="h-4 w-4 shrink-0 rounded border-slate-300 text-slate-900 focus:ring-2 focus:ring-slate-500"
          />
          <span>
            I understand the privacy notice for browser speech preview and Groq
            transcription.
          </span>
        </label>

        <button
          type="submit"
          disabled={!confirmedAdult || !confirmedNotice}
          className="mt-2 w-full rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Continue to exam lobby
        </button>
      </form>
    </section>
  );
}
