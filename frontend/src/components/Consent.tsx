import { FormEvent, useState } from "react";
import { Button } from "./ui";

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
      className="space-y-4 rounded-xl border p-5 sm:p-6"
      style={{
        backgroundColor: "var(--rz-surface-subtle)",
        borderColor: "var(--rz-border)",
      }}
    >
      <h2
        id="consent-heading"
        className="text-lg font-bold"
        style={{ color: "var(--rz-ink)" }}
      >
        Privacy &amp; Exam Notice
      </h2>
      <p className="text-sm" style={{ color: "var(--rz-text-secondary)" }}>
        Welcome, <span className="font-semibold">{displayName}</span>. Before
        starting a mock exam or individual skill session, please review how
        Rumzhi handles your data:
      </p>

      <ul
        className="list-disc space-y-2 pl-5 text-sm"
        style={{ color: "var(--rz-text-secondary)" }}
      >
        <li>
          <strong>Adults (18+) only:</strong> This practice suite is intended for
          adult learners.
        </li>
        <li>
          <strong>No raw audio stored:</strong> Rumzhi never saves user audio
          recordings; written answers, mistake-bank items, transcripts, and
          practice reports are kept so you can track progress.
        </li>
        <li>
          <strong>Speech processing:</strong> In voice mode, the live on-screen
          preview uses your browser&apos;s speech recognition service (in Chrome
          and Edge this may send audio to the browser vendor), and finalized
          audio utterances are sent to Groq for transcription.
        </li>
        <li>
          <strong>Practice estimate only:</strong> Scores and feedback are
          unofficial estimates. Pronunciation is not assessed in this version.
          Rumzhi is not affiliated with the Goethe-Institut or telc.
        </li>
      </ul>

      <form onSubmit={handleSubmit} className="space-y-3 pt-2">
        <label
          className="flex cursor-pointer items-start gap-2.5 text-sm"
          style={{ color: "var(--rz-ink)" }}
        >
          <input
            type="checkbox"
            checked={confirmedAdult}
            onChange={(e) => setConfirmedAdult(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded"
            style={{ accentColor: "var(--rz-brand)" }}
          />
          <span>I confirm that I am 18 years of age or older.</span>
        </label>

        <label
          className="flex cursor-pointer items-start gap-2.5 text-sm"
          style={{ color: "var(--rz-ink)" }}
        >
          <input
            type="checkbox"
            checked={confirmedNotice}
            onChange={(e) => setConfirmedNotice(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded"
            style={{ accentColor: "var(--rz-brand)" }}
          />
          <span>
            I understand the privacy notice and that this is a practice estimate,
            not an official exam result.
          </span>
        </label>

        <div className="pt-2">
          <Button
            type="submit"
            variant="primary"
            disabled={!confirmedAdult || !confirmedNotice}
          >
            Continue to exam lobby
          </Button>
        </div>
      </form>
    </section>
  );
}
