import { useMemo, useState } from "react";
import type { CatalogFile, PublicExamProfile } from "../lib/ws";
import { Badge, Button, Select } from "./ui";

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

  return (
    <section
      aria-labelledby="profile-selector-heading"
      className="rz-enter mt-6 space-y-5 rounded-xl border p-4 sm:p-6"
      style={{
        backgroundColor: "var(--rz-surface-subtle)",
        borderColor: "var(--rz-border)",
      }}
    >
      <div>
        <h2
          id="profile-selector-heading"
          className="text-lg font-semibold"
          style={{ color: "var(--rz-ink)" }}
        >
          {title}
        </h2>
        <p className="mt-1 text-sm" style={{ color: "var(--rz-text-muted)" }}>
          Select your target language, exam, and level. Additional exams are
          listed below as coming soon.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Select
          label="Language"
          value={selectedLang?.code ?? ""}
          onValueChange={handleLanguageChange}
          options={catalog.languages.map((lang) => {
            const avail = lang.exams.some((ex) =>
              ex.levels.some((lv) => lv.available),
            );
            return {
              value: lang.code,
              label: lang.name,
              disabled: !avail,
              badge: avail ? undefined : "Coming soon",
            };
          })}
        />

        <Select
          label="Exam"
          value={selectedExam?.code ?? ""}
          onValueChange={handleExamChange}
          options={exams.map((exam) => {
            const avail = exam.levels.some((lv) => lv.available);
            return {
              value: exam.code,
              label: exam.name,
              disabled: !avail,
              badge: avail ? undefined : "Coming soon",
            };
          })}
        />

        <Select
          label="Level"
          value={selectedLevel?.profile_id ?? ""}
          onValueChange={setSelectedProfileId}
          options={levels.map((level) => ({
            value: level.profile_id,
            label: level.name,
            disabled: !level.available,
            badge: level.available ? undefined : "Coming soon",
          }))}
        />
      </div>

      <div
        className="rounded-xl border p-4"
        style={{
          backgroundColor: "var(--rz-surface)",
          borderColor: "var(--rz-border)",
        }}
      >
        {isSelectionAvailable && activeMeta ? (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
                {activeMeta.display_name}
              </p>
              <p className="mt-0.5 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                {activeMeta.short_label}
              </p>
            </div>
            <Badge tone="success">Available</Badge>
          </div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
              This exam profile is not available yet.
            </p>
            <Badge tone="warning">Coming soon</Badge>
          </div>
        )}
      </div>

      <div className="space-y-2">
        <p
          className="text-xs font-semibold uppercase tracking-wide"
          style={{ color: "var(--rz-text-muted)" }}
        >
          Catalog overview
        </p>
        <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {catalog.languages.flatMap((lang) =>
            lang.exams.flatMap((exam) =>
              exam.levels.map((level) => (
                <li
                  key={level.profile_id}
                  className="flex items-center justify-between gap-2 rounded-xl border px-3 py-2 text-xs"
                  style={{
                    backgroundColor: level.available
                      ? "var(--rz-success-bg)"
                      : "var(--rz-surface)",
                    borderColor: level.available
                      ? "var(--rz-success-border)"
                      : "var(--rz-border)",
                    color: level.available
                      ? "var(--rz-ink)"
                      : "var(--rz-text-muted)",
                  }}
                >
                  <span>
                    {lang.name} · {exam.name} · {level.name}
                  </span>
                  <Badge tone={level.available ? "success" : "neutral"}>
                    {level.available ? "Ready" : "Coming soon"}
                  </Badge>
                </li>
              )),
            ),
          )}
        </ul>
      </div>

      <div className="flex justify-end">
        <Button
          variant="primary"
          disabled={!isSelectionAvailable || !selectedLevel}
          onClick={() => {
            if (selectedLevel && isSelectionAvailable) {
              onConfirm(selectedLevel.profile_id);
            }
          }}
        >
          {submitLabel}
        </Button>
      </div>
    </section>
  );
}
