import type { ExamReportData, StoredTurnItem } from "../lib/ws";
import { AnimatedCounter } from "./ui/MotionPrimitives";

interface ReportProps {
  report: ExamReportData;
  turns?: StoredTurnItem[];
  startedAt?: string;
  onBackToLobby: () => void;
  onOpenHistory: () => void;
}

export function Report({
  report,
  turns,
  startedAt,
  onBackToLobby,
  onOpenHistory,
}: ReportProps) {
  const formattedDate = startedAt
    ? new Date(startedAt).toLocaleString()
    : null;

  return (
    <section
      aria-labelledby="report-heading"
      className="sp-enter mt-6 space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 id="report-heading" className="text-xl font-semibold text-slate-900">
            Feedback Report
          </h2>
          {formattedDate && (
            <p className="mt-0.5 text-xs text-slate-500">
              Session date: {formattedDate}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={onOpenHistory}
            className="rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
          >
            Past sessions
          </button>
          <button
            type="button"
            onClick={onBackToLobby}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500"
          >
            Back to lobby
          </button>
        </div>
      </div>

      <div
        role="note"
        className="rounded-xl border border-amber-300 bg-amber-50 px-4 py-3 text-sm font-medium text-amber-950"
      >
        {report.disclaimer}
      </div>

      {report.low_talk_share_flagged && report.low_talk_share_note && (
        <div
          role="alert"
          className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-900"
        >
          <strong>Low talk share warning:</strong> {report.low_talk_share_note}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Task fulfilment
          </p>
          <p className="mt-1 text-2xl font-bold text-slate-900">
            {report.task_fulfilment.score !== null ? (
              <AnimatedCounter value={report.task_fulfilment.score} suffix=" / 5" />
            ) : (
              "N/A"
            )}
          </p>
          <p className="mt-2 text-sm text-slate-700">
            {report.task_fulfilment.reason}
          </p>
          {report.task_fulfilment.examples.length > 0 && (
            <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 text-xs text-slate-600">
              {report.task_fulfilment.examples.map((ex, idx) => (
                <li key={idx} className="italic">
                  &ldquo;{ex}&rdquo;
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Language
          </p>
          <p className="mt-1 text-2xl font-bold text-slate-900">
            {report.language.score !== null ? (
              <AnimatedCounter value={report.language.score} suffix=" / 5" />
            ) : (
              "N/A"
            )}
          </p>
          <p className="mt-2 text-sm text-slate-700">{report.language.reason}</p>
          {report.language.examples.length > 0 && (
            <ul className="mt-3 space-y-1.5 border-t border-slate-100 pt-2.5 text-xs text-slate-600">
              {report.language.examples.map((ex, idx) => (
                <li key={idx} className="italic">
                  &ldquo;{ex}&rdquo;
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-5 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Pronunciation
          </p>
          <p className="mt-1 text-lg font-semibold text-slate-700">
            {report.pronunciation.text}
          </p>
          <p className="mt-2 text-xs text-slate-600">
            Audio pronunciation scoring is not included in this release.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
            Top Mistakes &amp; Corrections
          </h3>
          {report.mistakes.length === 0 ? (
            <p className="mt-3 text-sm text-slate-600">
              No specific grammar or phrasing mistakes were flagged.
            </p>
          ) : (
            <ul className="mt-3 space-y-3">
              {report.mistakes.map((item, idx) => (
                <li
                  key={idx}
                  className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-sm"
                >
                  <p className="text-rose-800">
                    <span className="font-semibold">Said:</span>{" "}
                    <span className="italic">&ldquo;{item.mistake}&rdquo;</span>
                  </p>
                  <p className="mt-1 text-emerald-900">
                    <span className="font-semibold">Better:</span>{" "}
                    {item.correction}
                  </p>
                  <p className="mt-1 text-xs text-slate-600">{item.note}</p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
            5 Useful Phrases to Practise
          </h3>
          <ul className="mt-3 space-y-2">
            {report.phrases_to_practise.map((phrase, idx) => (
              <li
                key={idx}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-800"
              >
                {phrase}
              </li>
            ))}
          </ul>
        </div>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-600">
          Speaking Share per Part (target &ge;{" "}
          {Math.round(report.talk_share.threshold * 100)}%)
        </h3>
        <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
          {Object.entries(report.talk_share.parts).map(([partName, stats]) => (
            <div
              key={partName}
              className={`flex items-center justify-between rounded-lg border px-3.5 py-2.5 text-xs ${
                stats.low_talk_share
                  ? "border-rose-300 bg-rose-50 text-rose-900"
                  : "border-slate-200 bg-slate-50 text-slate-800"
              }`}
            >
              <span className="font-semibold">{partName}</span>
              <span>
                {stats.user_share === null
                  ? "No turns"
                  : `${Math.round(stats.user_share * 100)}% (${stats.user_words} user / ${stats.bot_words} bot words)`}
                {stats.low_talk_share ? " — Low share" : ""}
              </span>
            </div>
          ))}
        </div>
      </div>

      {turns && turns.length > 0 && (
        <details className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <summary className="cursor-pointer text-sm font-semibold text-slate-800">
            Saved Session Transcript ({turns.length} turns)
          </summary>
          <div className="mt-3 max-h-72 space-y-2 overflow-y-auto pr-1">
            {turns.map((turn, idx) => (
              <div
                key={idx}
                className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-800"
              >
                <span className="font-semibold uppercase text-slate-600">
                  [{turn.part}] {turn.speaker}:
                </span>{" "}
                {turn.text}
              </div>
            ))}
          </div>
        </details>
      )}
    </section>
  );
}
