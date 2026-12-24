import type { SessionVoiceInfo, SessionVoiceRoleInfo } from "../../lib/ws";

interface AnimatedExamStageProps {
  voiceInfo: SessionVoiceInfo | null;
  activeRole: "examiner" | "partner" | null;
  botState: "listening" | "thinking" | "speaking" | "idle";
  mode?: "exam" | "simulation";
  personaRoleLabel?: string;
}

function CharacterPortrait({
  gender,
  role,
  isSpeaking,
}: {
  gender: "female" | "male" | "unknown";
  role: "examiner" | "partner";
  isSpeaking: boolean;
}) {
  const isExaminer = role === "examiner";
  const outfitColor = isExaminer ? "#312e81" : "#0f766e";
  const accentColor = isExaminer ? "#6366f1" : "#14b8a6";
  const hairColor =
    gender === "female"
      ? isExaminer
        ? "#4338ca"
        : "#7c2d12"
      : isExaminer
        ? "#1e293b"
        : "#57534e";

  return (
    <div
      className={`relative flex h-16 w-16 shrink-0 items-center justify-center rounded-full border-2 ${
        isSpeaking
          ? `${isExaminer ? "border-indigo-500 bg-indigo-50" : "border-teal-500 bg-teal-50"} rz-person-bob`
          : "border-slate-300 bg-slate-100"
      }`}
      aria-hidden="true"
    >
      {isSpeaking && (
        <span
          className={`rz-voice-halo pointer-events-none absolute -inset-1.5 rounded-full border-2 ${
            isExaminer ? "border-indigo-400" : "border-teal-400"
          }`}
        />
      )}

      <svg
        viewBox="0 0 64 64"
        className="h-14 w-14 overflow-visible"
        role="presentation"
      >
        {/* Shoulders / attire */}
        <path
          d="M12 60 C12 46, 22 42, 32 42 C42 42, 52 46, 52 60 Z"
          fill={outfitColor}
        />
        {isExaminer ? (
          <path d="M26 42 L32 52 L38 42 Z" fill="#e0e7ff" />
        ) : (
          <path
            d="M25 43 Q32 48 39 43"
            fill="none"
            stroke="#ccfbf1"
            strokeWidth="2.5"
            strokeLinecap="round"
          />
        )}

        {/* Back hair for female */}
        {gender === "female" && (
          <path
            d="M16 32 C15 16, 23 10, 32 10 C41 10, 49 16, 48 32 L50 42 C46 44, 42 42, 42 38 L22 38 C22 42, 18 44, 14 42 Z"
            fill={hairColor}
          />
        )}

        {/* Neck & Face */}
        <rect x="28" y="36" width="8" height="8" rx="3" fill="#f1c29b" />
        <ellipse cx="32" cy="27" rx="12" ry="13" fill="#f7cfb0" />

        {/* Front hair styling matched to gender */}
        {gender === "female" ? (
          <path
            d="M20 25 C20 14, 29 11, 35 12 C42 13, 44 20, 44 25 C40 20, 35 18, 29 20 C25 21, 22 23, 20 25 Z"
            fill={hairColor}
          />
        ) : gender === "male" ? (
          <path
            d="M20 23 C20 13, 26 10, 33 10 C40 10, 44 15, 44 23 C41 18, 36 16, 30 17 C25 18, 22 20, 20 23 Z"
            fill={hairColor}
          />
        ) : (
          <path
            d="M20 23 C21 14, 26 11, 32 11 C38 11, 43 14, 44 23 C39 19, 25 19, 20 23 Z"
            fill="#475569"
          />
        )}

        {/* Eyes */}
        <circle cx="27.5" cy="26.5" r="1.5" fill="#1e293b" />
        <circle cx="36.5" cy="26.5" r="1.5" fill="#1e293b" />

        {/* Animated mouth synced to active speaking state */}
        {isSpeaking ? (
          <ellipse
            cx="32"
            cy="33.5"
            rx="3.8"
            ry="2.6"
            fill="#9f1239"
            className="rz-mouth-talk"
          />
        ) : (
          <path
            d="M28.5 33 Q32 35.5 35.5 33"
            fill="none"
            stroke="#9a3412"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        )}

        {/* Role pin */}
        <circle cx="44" cy="52" r="3" fill={accentColor} />
      </svg>
    </div>
  );
}

function CharacterCard({
  role,
  info,
  fallbackName,
  isSpeaking,
  botState,
  roleLabelOverride,
}: {
  role: "examiner" | "partner";
  info: SessionVoiceRoleInfo | null;
  fallbackName: string;
  isSpeaking: boolean;
  botState: "listening" | "thinking" | "speaking" | "idle";
  roleLabelOverride?: string;
}) {
  const gender = info?.gender ?? "unknown";
  const name = info?.name ?? fallbackName;
  const roleLabel =
    roleLabelOverride ??
    (role === "examiner" ? "Examiner · Prüfer/in" : "Partner · Kandidat/in");
  const genderTag =
    gender === "female"
      ? "Female voice"
      : gender === "male"
        ? "Male voice"
        : "Voice";

  const statusText = isSpeaking
    ? "Speaking..."
    : botState === "thinking"
      ? "Preparing..."
      : botState === "listening"
        ? "Listening"
        : "Standby";

  return (
    <div
      data-testid={`stage-character-${role}`}
      data-gender={gender}
      data-speaking={isSpeaking ? "true" : "false"}
      className={`flex items-center gap-3.5 rounded-xl border p-3.5 transition ${
        isSpeaking
          ? role === "examiner"
            ? "border-indigo-400 bg-indigo-50/70 shadow-sm"
            : "border-teal-400 bg-teal-50/70 shadow-sm"
          : "border-slate-200 bg-white"
      }`}
    >
      <CharacterPortrait
        gender={gender}
        role={role}
        isSpeaking={isSpeaking}
      />

      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center justify-between gap-1.5">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-slate-700">
            {roleLabel}
          </span>
          <span
            className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
              isSpeaking
                ? "border-sky-300 bg-sky-50 text-sky-900"
                : "border-slate-200 bg-slate-100 text-slate-700"
            }`}
          >
            {statusText}
          </span>
        </div>

        <p className="mt-0.5 truncate text-sm font-semibold text-slate-900">
          {name}
        </p>
        <p className="truncate text-[11px] text-slate-600">
          {genderTag}
          {info?.voice ? ` · ${info.voice}` : ""}
        </p>
      </div>
    </div>
  );
}

export function AnimatedExamStage({
  voiceInfo,
  activeRole,
  botState,
  mode = "exam",
  personaRoleLabel,
}: AnimatedExamStageProps) {
  const isSpeakingNow = botState === "speaking";

  if (mode === "simulation") {
    return (
      <section
        aria-label="Speaking Simulation Persona Stage"
        aria-live="polite"
        className="rz-enter"
      >
        <CharacterCard
          role="partner"
          info={voiceInfo?.partner ?? null}
          fallbackName={personaRoleLabel ?? "Conversation Partner"}
          roleLabelOverride={personaRoleLabel ?? "Roleplay Partner"}
          isSpeaking={isSpeakingNow && activeRole === "partner"}
          botState={botState}
        />
      </section>
    );
  }

  return (
    <section
      aria-label="Full Mock Animated Speaking Stage"
      aria-live="polite"
      className="rz-enter grid grid-cols-1 gap-3 sm:grid-cols-2"
    >
      <CharacterCard
        role="examiner"
        info={voiceInfo?.examiner ?? null}
        fallbackName="Examiner"
        isSpeaking={isSpeakingNow && activeRole === "examiner"}
        botState={botState}
      />
      <CharacterCard
        role="partner"
        info={voiceInfo?.partner ?? null}
        fallbackName="Partner"
        isSpeaking={isSpeakingNow && activeRole === "partner"}
        botState={botState}
      />
    </section>
  );
}
