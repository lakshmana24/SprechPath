import { useEffect, useRef } from "react";
import type { TranscriptEntry } from "../lib/ws";

interface TranscriptProps {
  entries: TranscriptEntry[];
  interimText: string;
  partnerName?: string;
}

const SPEAKER_META: Record<
  TranscriptEntry["speaker"],
  { label: string; badgeClass: string; containerClass: string }
> = {
  examiner: {
    label: "Examiner (Prüfer/in)",
    badgeClass: "bg-slate-200 text-slate-800",
    containerClass: "border-slate-200 bg-slate-50",
  },
  partner: {
    label: "Partner (Lukas)",
    badgeClass: "bg-sky-100 text-sky-900",
    containerClass: "border-sky-200 bg-sky-50/70",
  },
  user: {
    label: "You",
    badgeClass: "bg-emerald-100 text-emerald-900",
    containerClass: "border-emerald-200 bg-emerald-50/70",
  },
};

export function Transcript({
  entries,
  interimText,
  partnerName,
}: TranscriptProps) {
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [entries, interimText]);

  return (
    <div
      className="flex h-80 flex-col rounded-xl border border-slate-200 bg-white shadow-sm"
      aria-label="Live transcript"
    >
      <div className="border-b border-slate-200 px-4 py-2.5">
        <h3 className="text-sm font-semibold text-slate-800">
          Live Transcript
        </h3>
      </div>

      <div
        className="flex-1 space-y-3 overflow-y-auto p-4"
        aria-live="polite"
        aria-relevant="additions text"
      >
        {entries.length === 0 && !interimText && (
          <p className="text-sm text-slate-500">
            Waiting for the examiner to start...
          </p>
        )}

        {entries.map((entry) => {
          const meta = SPEAKER_META[entry.speaker];
          const label =
            entry.speaker === "partner" && partnerName
              ? `Partner (${partnerName})`
              : meta.label;
          return (
            <div
              key={entry.id}
              className={`rounded-lg border p-3 ${meta.containerClass}`}
            >
              <span
                className={`inline-block rounded px-2 py-0.5 text-xs font-semibold ${meta.badgeClass}`}
              >
                {label}
              </span>
              <p className="mt-1.5 text-sm leading-relaxed text-slate-900">
                {entry.text}
              </p>
            </div>
          );
        })}

        {interimText && (
          <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-3 text-slate-500">
            <span className="inline-block rounded bg-slate-200 px-2 py-0.5 text-xs font-semibold text-slate-700">
              You (live preview)
            </span>
            <p className="mt-1.5 text-sm italic">{interimText}</p>
          </div>
        )}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
