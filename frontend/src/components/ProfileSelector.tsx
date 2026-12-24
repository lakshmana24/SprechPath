import { useMemo, useState } from "react";
import type { CatalogFile, PublicExamProfile } from "../lib/ws";

interface ProfileSelectorProps {
  catalog: CatalogFile;
  profiles: Record<string, PublicExamProfile>;
  initialProfileId?: string | null;
  onConfirm: (profileId: string) => void;
  title?: string;
  submitLabel?: string;
}

export function ProfileSelector({
  catalog,
  profiles,
  initialProfileId,
  onConfirm,
  title = "Choose your exam",
  submitLabel = "Continue to practice",
}: ProfileSelectorProps) {
  const initialSelection = useMemo(() => {
    const targetId = initialProfileId || catalog.default_profile_id;
    for (const lang of catalog.languages) {
      for (const exam of lang.exams) {
        const level = exam.levels.find((lv) => lv.profile_id === targetId);
        if (level) {
          return {
            langCode: lang.code,
            examCode: exam.code,
            profileId: level.profile_id,
          };
        }
      }
    }
    const firstLang = catalog.languages[0];
    const firstExam = firstLang?.exams[0];
    const firstLevel = firstExam?.levels[0];
    return {
      langCode: firstLang?.code ?? "",
      examCode: firstExam?.code ?? "",
      profileId: firstLevel?.profile_id ?? catalog.default_profile_id,
    };
  }, [catalog, initialProfileId]);

  const [selectedLangCode, setSelectedLangCode] = useState(
    initialSelection.langCode,
  );
  const [selectedExamCode, setSelectedExamCode] = useState(
    initialSelection.examCode,
  );
  const [selectedProfileId, setSelectedProfileId] = useState(
    initialSelection.profileId,
  );

  const selectedLang =
    catalog.languages.find((l) => l.code === selectedLangCode) ??
    catalog.languages[0];
  const exams = selectedLang?.exams ?? [];
  const selectedExam =
    exams.find((e) => e.code === selectedExamCode) ?? exams[0];
  const levels = selectedExam?.levels ?? [];
  const selectedLevel =
    levels.find((lv) => lv.profile_id === selectedProfileId) ?? levels[0];

  const isSelectionAvailable = Boolean(
    selectedLevel?.available && profiles[selectedLevel.profile_id],
  );
  const activeMeta = selectedLevel
    ? profiles[selectedLevel.profile_id]
    : undefined;

  function handleLanguageChange(nextLangCode: string) {
    setSelectedLangCode(nextLangCode);
    const nextLang = catalog.languages.find((l) => l.code === nextLangCode);
    const nextExam =
      nextLang?.exams.find((e) => e.levels.some((lv) => lv.available)) ??
      nextLang?.exams[0];
    setSelectedExamCode(nextExam?.code ?? "");
    const nextLevel =
      nextExam?.levels.find((lv) => lv.available) ?? nextExam?.levels[0];
    setSelectedProfileId(nextLevel?.profile_id ?? "");
  }

  function handleExamChange(nextExamCode: string) {
    setSelectedExamCode(nextExamCode);
    const nextExam = exams.find((e) => e.code === nextExamCode);
    const nextLevel =
      nextExam?.levels.find((lv) => lv.available) ?? nextExam?.levels[0];
    setSelectedProfileId(nextLevel?.profile_id ?? "");
  }

  function handleLevelChange(nextProfileId: string) {
    setSelectedProfileId(nextProfileId);
  }

  return (
    <section
      aria-labelledby="profile-selector-heading"
      className="rz-enter mt-6 space-y-5 rounded-xl border border-slate-200 bg-slate-50 p-4 sm:p-6"
    >
      <div>
        <h2
          id="profile-selector-heading"
          className="text-lg font-semibold text-slate-900"
        >
          {title}
        </h2>
        <p className="mt-1 text-sm text-slate-700">
          Select your target language, exam, and level. Additional exams are
          listed below as coming soon.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <label className="block text-xs font-semibold text-slate-800">
          Language
          <select
            value={selectedLang?.code ?? ""}
            onChange={(e) => handleLanguageChange(e.target.value)}
            className="mt-1.5 block min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400"
          >
            {catalog.languages.map((lang) => {
              const langAvailable = lang.exams.some((ex) =>
                ex.levels.some((lv) => lv.available),
              );
              return (
                <option
                  key={lang.code}
                  value={lang.code}
                  disabled={!langAvailable}
                >
                  {lang.name}
                  {!langAvailable ? " (Coming soon)" : ""}
                </option>
              );
            })}
          </select>
        </label>

        <label className="block text-xs font-semibold text-slate-800">
          Exam
          <select
            value={selectedExam?.code ?? ""}
            onChange={(e) => handleExamChange(e.target.value)}
            className="mt-1.5 block min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400"
          >
            {exams.map((exam) => {
              const examAvailable = exam.levels.some((lv) => lv.available);
              return (
                <option
                  key={exam.code}
                  value={exam.code}
                  disabled={!examAvailable}
                >
                  {exam.name}
                  {!examAvailable ? " (Coming soon)" : ""}
                </option>
              );
            })}
          </select>
        </label>

        <label className="block text-xs font-semibold text-slate-800">
          Level
          <select
            value={selectedLevel?.profile_id ?? ""}
            onChange={(e) => handleLevelChange(e.target.value)}
            className="mt-1.5 block min-h-[44px] w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal text-slate-900 focus:border-slate-500 focus:outline-none focus:ring-2 focus:ring-slate-400"
          >
            {levels.map((level) => (
              <option
                key={level.profile_id}
                value={level.profile_id}
                disabled={!level.available}
              >
                {level.name}
                {!level.available ? " (Coming soon)" : ""}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4">
        {isSelectionAvailable && activeMeta ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold text-slate-900">
                {activeMeta.short_label}
              </p>
              <p className="mt-0.5 text-xs text-slate-600">
                {activeMeta.non_affiliation_notice}
              </p>
            </div>
            <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-900">
              Available
            </span>
          </div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-slate-700">
              This exam profile is not available yet.
            </p>
            <span className="rounded-full border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-900">
              Coming soon
            </span>
          </div>
        )}
      </div>

      <div className="space-y-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-600">
          Catalog overview
        </p>
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {catalog.languages.flatMap((lang) =>
            lang.exams.flatMap((exam) =>
              exam.levels.map((level) => (
                <li
                  key={level.profile_id}
                  className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs ${
                    level.available
                      ? "border-emerald-200 bg-emerald-50/50 text-slate-900"
                      : "border-slate-200 bg-white text-slate-500"
                  }`}
                >
                  <span>
                    {lang.name} · {exam.name} · {level.name}
                  </span>
                  <span
                    className={`shrink-0 rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                      level.available
                        ? "bg-emerald-100 text-emerald-900"
                        : "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {level.available ? "Ready" : "Coming soon"}
                  </span>
                </li>
              )),
            ),
          )}
        </ul>
      </div>

      <div className="flex justify-end">
        <button
          type="button"
          disabled={!isSelectionAvailable || !selectedLevel}
          onClick={() => {
            if (selectedLevel && isSelectionAvailable) {
              onConfirm(selectedLevel.profile_id);
            }
          }}
          className="rz-choice-btn min-h-[44px] rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-400 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {submitLabel}
        </button>
      </div>
    </section>
  );
}
