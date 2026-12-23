import { useState } from "react";
import type {
  ExamCard,
  ExamPart,
  IntroCard,
  TalkShareSummary,
  Teil1Card,
  Teil2Card,
  Teil3Card,
} from "../lib/ws";

interface CardsProps {
  part: ExamPart;
  card: ExamCard;
  talkShare: TalkShareSummary | null;
}

export function Cards({ part, card, talkShare }: CardsProps) {
  const [flippedCardKey, setFlippedCardKey] = useState<string | null>(null);

  function toggleFlip(key: string) {
    setFlippedCardKey((prev) => (prev === key ? null : key));
  }

  if (part === "INTRO" && card && "prompts" in card) {
    const intro = card as IntroCard;
    return (
      <div className="sp-enter rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
          Vorstellung
        </h3>
        <p className="mt-1 text-sm text-slate-700">
          Introduce yourself in simple German:
        </p>
        <ul className="mt-3 space-y-2">
          {intro.prompts.map((item) => (
            <li
              key={item}
              className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-medium text-slate-800"
            >
              {item}
            </li>
          ))}
        </ul>
      </div>
    );
  }

  if (part === "TEIL1" && card && "user_cards" in card) {
    const t1 = card as Teil1Card;
    return (
      <div className="sp-enter rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Teil 1 Cards — {t1.theme}
          </h3>
          <span className="rounded-full border border-slate-300 bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-800">
            {t1.subphase === "user_ask"
              ? "Your turn: ask a question"
              : "Your turn: answer partner"}
          </span>
        </div>
        <p className="mt-1 text-xs text-slate-500">
          Tap or press Enter on any card to flip for A2 question starters.
        </p>

        <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
          {t1.user_cards.map((keyword, index) => {
            const isActive = index === t1.active_card_index;
            const isDone = index < t1.active_card_index;
            const flipKey = `t1-${keyword}`;
            const flipped = flippedCardKey === flipKey;
            return (
              <button
                key={keyword}
                type="button"
                aria-pressed={flipped}
                onClick={() => toggleFlip(flipKey)}
                className="sp-flip-perspective block w-full rounded-lg text-left focus-visible:ring-2 focus-visible:ring-sky-500 focus-visible:ring-offset-2"
              >
                <div
                  className={`sp-flip-inner min-h-[84px] rounded-lg ${flipped ? "is-flipped" : ""}`}
                >
                  <div
                    className={`sp-flip-face rounded-lg border p-3.5 ${
                      isActive
                        ? "border-slate-900 bg-slate-900 text-white"
                        : isDone
                          ? "border-slate-200 bg-slate-100 text-slate-500"
                          : "border-slate-200 bg-slate-50 text-slate-800"
                    }`}
                  >
                    <div className="flex items-center justify-between text-xs">
                      <span>Card {index + 1}</span>
                      <span>
                        {isActive ? "Active" : isDone ? "Done" : "Upcoming"}
                      </span>
                    </div>
                    <p className="mt-1 text-base font-semibold">{keyword}</p>
                  </div>

                  <div className="sp-flip-face sp-flip-back flex flex-col justify-center rounded-lg border border-sky-300 bg-sky-50 p-3 text-xs text-sky-900">
                    <span className="font-semibold">A2 Tip ({keyword})</span>
                    <span className="mt-0.5">
                      Wann / Wo / Wie oft ...? (du-Form)
                    </span>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    );
  }

  if (part === "TEIL2" && card && "keywords" in card) {
    const t2 = card as Teil2Card;
    const flipped = flippedCardKey === `t2-${t2.prompt}`;
    return (
      <div className="sp-enter rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Teil 2 Topic Card
          </h3>
          <button
            type="button"
            aria-pressed={flipped}
            onClick={() => toggleFlip(`t2-${t2.prompt}`)}
            className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            {flipped ? "Show topic" : "Flip for A2 structure hint"}
          </button>
        </div>

        <div className="sp-flip-perspective mt-2">
          <div className={`sp-flip-inner ${flipped ? "is-flipped" : ""}`}>
            <div className="sp-flip-face">
              <p className="text-lg font-semibold text-slate-900">{t2.prompt}</p>
              <p className="mt-2 text-xs text-slate-600">
                Guiding points (speak for 30–60 seconds):
              </p>
              <ul className="mt-3 grid grid-cols-2 gap-2">
                {t2.keywords.map((kw) => (
                  <li
                    key={kw}
                    className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-medium text-slate-800"
                  >
                    {kw}
                  </li>
                ))}
              </ul>
            </div>

            <div className="sp-flip-face sp-flip-back rounded-lg border border-sky-200 bg-sky-50 p-4 text-xs leading-relaxed text-sky-900">
              <p className="font-semibold">Speaking Structure Hint (A2)</p>
              <p className="mt-1">
                Start with a greeting/intro, cover each keyword in 1–2 short
                sentences (Präsens / Perfekt), and finish with a brief summary.
              </p>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (part === "TEIL3" && card && "user_schedule" in card) {
    const t3 = card as Teil3Card;
    const flipped = flippedCardKey === `t3-${t3.title}`;
    return (
      <div className="sp-enter rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
            Teil 3 — {t3.title}
          </h3>
          <button
            type="button"
            aria-pressed={flipped}
            onClick={() => toggleFlip(`t3-${t3.title}`)}
            className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
          >
            {flipped ? "Show schedule" : "Flip for planning phrases"}
          </button>
        </div>

        <div className="sp-flip-perspective mt-2">
          <div className={`sp-flip-inner ${flipped ? "is-flipped" : ""}`}>
            <div className="sp-flip-face">
              <p className="text-sm text-slate-800">{t3.situation}</p>
              <div className="mt-4 overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                      <th className="py-2 pr-3">Time</th>
                      <th className="py-2 pr-3">Your schedule</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {t3.user_schedule.map((slot) => (
                      <tr key={slot.time} className="border-b border-slate-100">
                        <td className="py-2 pr-3 font-medium text-slate-900">
                          {slot.time}
                        </td>
                        <td className="py-2 pr-3 text-slate-700">
                          {slot.activity}
                        </td>
                        <td className="py-2">
                          <span
                            className={`inline-block rounded-full border px-2 py-0.5 text-xs font-medium ${
                              slot.free
                                ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                                : "border-slate-300 bg-slate-100 text-slate-700"
                            }`}
                          >
                            {slot.free ? "Free" : "Busy"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="sp-flip-face sp-flip-back rounded-lg border border-sky-200 bg-sky-50 p-4 text-xs leading-relaxed text-sky-900">
              <p className="font-semibold">A2 Planning Starters (du / Sie)</p>
              <ul className="mt-2 list-disc space-y-1 pl-4">
                <li>
                  <em>Hast du am Freitag um ... Uhr Zeit?</em>
                </li>
                <li>
                  <em>Das geht leider nicht, da habe ich ...</em>
                </li>
                <li>
                  <em>Ja, das passt mir gut! Wollen wir zusammen ...?</em>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (part === "FINISHED" || part === "REPORT") {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h3 className="text-base font-semibold text-slate-900">
          Mock Exam Complete
        </h3>
        <p className="mt-1 text-sm text-slate-600">
          Your speaking summary is below. Open the full feedback report to see
          rubric scores and examples.
        </p>
        {talkShare && (
          <div className="mt-4 space-y-2">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Talk share summary (target &ge;{" "}
              {Math.round(talkShare.threshold * 100)}%)
            </p>
            {Object.entries(talkShare.parts).map(([partName, stats]) => (
              <div
                key={partName}
                className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <span className="font-semibold text-slate-800">{partName}</span>
                <span className="text-slate-700">
                  {stats.user_share === null
                    ? "No turns"
                    : `${Math.round(stats.user_share * 100)}% (${stats.user_words} user / ${stats.bot_words} bot words)`}
                  {stats.low_talk_share ? " — Low talk share" : ""}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-600 shadow-sm">
      Preparing exam cards...
    </div>
  );
}
