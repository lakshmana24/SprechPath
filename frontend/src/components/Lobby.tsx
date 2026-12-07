interface LobbyProps {
  displayName: string;
  onStartExam: () => void;
  onOpenHistory: () => void;
}

export function Lobby({ displayName, onStartExam, onOpenHistory }: LobbyProps) {
  return (
    <section
      aria-labelledby="lobby-heading"
      className="mt-6 rounded-xl border border-slate-200 bg-slate-50 p-6"
    >
      <h2 id="lobby-heading" className="text-lg font-semibold text-slate-900">
        Mock Goethe-Zertifikat A2 Exam Lobby
      </h2>
      <p className="mt-2 text-sm text-slate-700">
        Ready to practise, <span className="font-semibold">{displayName}</span>?
        You will speak in German with an AI examiner and a friendly AI partner
        across four short steps (about 15 minutes total):
      </p>

      <ol className="mt-4 space-y-2 text-sm text-slate-700">
        <li className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5">
          <strong>Intro:</strong> Briefly introduce yourself (name, origin,
          where you learn German).
        </li>
        <li className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5">
          <strong>Teil 1 — Ask &amp; Answer:</strong> Ask your partner 4
          questions from your keyword cards and answer 4 questions from theirs.
        </li>
        <li className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5">
          <strong>Teil 2 — Tell a Story:</strong> Speak for 30–60 seconds on one
          topic card, then answer 1–2 short examiner questions.
        </li>
        <li className="rounded-lg border border-slate-200 bg-white px-3.5 py-2.5">
          <strong>Teil 3 — Plan Together:</strong> Compare schedules with your
          partner and agree on a shared time.
        </li>
      </ol>

      <div className="mt-4 rounded-lg border border-sky-200 bg-sky-50 px-3.5 py-2.5 text-xs text-sky-900">
        <strong>Voice mode active:</strong> Speak in German after the exam
        starts. Chrome or Edge gives the best experience for live speech
        preview; typed input remains available as a fallback.
      </div>

      <div className="mt-5 flex flex-wrap gap-3">
        <button
          type="button"
          onClick={onStartExam}
          className="flex-1 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500 focus:ring-offset-2"
        >
          Start mock exam
        </button>
        <button
          type="button"
          onClick={onOpenHistory}
          className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-800 transition hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
        >
          Past sessions
        </button>
      </div>
    </section>
  );
}
