import { type FormEvent, useEffect, useRef, useState } from "react";
import { classifyMicError, type VoiceCapture } from "../lib/audio";
import {
  BotSpeaker,
  isSpeechRecognitionSupported,
  isSpeechSynthesisSupported,
  LiveSpeechRecognizer,
} from "../lib/speech";
import {
  SimulationSocket,
  type SessionVoiceInfo,
  type SimulationGoalState,
  type SimulationReportData,
  type SimulationScenario,
  type StoredTurnItem,
  type TalkShareSummary,
  type TranscriptEntry,
} from "../lib/ws";
import { Transcript } from "./Transcript";
import { AnimatedExamStage } from "./ui/AnimatedExamStage";
import { FloatingHeartsBackground } from "./ui/HeartEffects";
import {
  Badge,
  Button,
  Card,
  Dialog,
  ErrorState,
  PageHeader,
  ProgressBar,
  Skeleton,
} from "./ui";

interface SimulationRoomProps {
  scenarioId: string;
  profileId: string;
  speechRecognitionLang?: string;
  ttsVoiceLang?: string;
  onExit: () => void;
  onOpenHistory: () => void;
}

type MicUiState =
  | "idle"
  | "starting"
  | "listening"
  | "speaking"
  | "thinking"
  | "bot_speaking"
  | "muted"
  | "unavailable";

const MAX_CLIENT_AUDIO_BYTES = 1572864;

export function SimulationReportView({
  report,
  turns,
  startedAt,
  onBack,
  onOpenHistory,
}: {
  report: SimulationReportData;
  turns?: StoredTurnItem[];
  startedAt?: string;
  onBack: () => void;
  onOpenHistory: () => void;
}) {
  const achievedCount = report.goals.filter((g) => g.achieved).length;
  const userSharePct =
    report.talk_share?.overall_user_share != null
      ? Math.round(report.talk_share.overall_user_share * 100)
      : null;

  return (
    <div className="rz-enter space-y-6">
      <PageHeader
        badge="Practice summary"
        badgeTone="sim"
        title={report.scenario_title}
        description={report.disclaimer}
        actions={
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={onOpenHistory}>
              View History
            </Button>
            <Button variant="primary" size="sm" onClick={onBack}>
              Back to Simulations
            </Button>
          </div>
        }
      />

      <Card className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            Coach Summary
          </h2>
          <Badge tone="neutral">No score · Ungraded practice</Badge>
        </div>
        <p className="text-sm leading-relaxed" style={{ color: "var(--rz-text-secondary)" }}>
          {report.summary}
        </p>
        <div
          className="flex flex-wrap gap-x-5 gap-y-1 pt-2 text-xs"
          style={{ color: "var(--rz-text-muted)" }}
        >
          <span>
            Goals covered: <strong>{achievedCount} / {report.goals.length}</strong>
          </span>
          {userSharePct !== null && (
            <span>
              Your talk share: <strong>{userSharePct}%</strong>
            </span>
          )}
          <span>
            Pronunciation: <strong>{report.pronunciation.text}</strong>
          </span>
          {startedAt && (
            <span>{new Date(startedAt).toLocaleString()}</span>
          )}
        </div>
      </Card>

      <Card className="space-y-3">
        <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
          Conversation Goals
        </h2>
        <ul className="space-y-2.5">
          {report.goals.map((goal) => (
            <li
              key={goal.id}
              className="rounded-xl p-3"
              style={{
                backgroundColor: "var(--rz-surface-muted)",
                border: "1px solid var(--rz-border)",
              }}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-sm font-semibold" style={{ color: "var(--rz-ink)" }}>
                  {goal.label}
                </span>
                <Badge tone={goal.achieved ? "success" : "neutral"}>
                  {goal.achieved ? "Covered" : "Try next time"}
                </Badge>
              </div>
              {goal.evidence && (
                <p
                  className="mt-1 text-xs italic"
                  style={{ color: "var(--rz-text-muted)" }}
                >
                  “{goal.evidence}”
                </p>
              )}
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            Spoken Tips (up to 3)
          </h2>
          {report.mistakes.length === 0 ? (
            <p className="text-sm" style={{ color: "var(--rz-text-muted)" }}>
              No major spoken issues flagged in this conversation.
            </p>
          ) : (
            <ul className="space-y-3">
              {report.mistakes.map((item, idx) => (
                <li
                  key={`${idx}-${item.mistake}`}
                  className="rounded-xl p-3 text-sm"
                  style={{
                    backgroundColor: "var(--rz-surface-muted)",
                    border: "1px solid var(--rz-border)",
                  }}
                >
                  <p style={{ color: "var(--rz-danger)" }}>
                    <strong>Said:</strong> {item.mistake}
                  </p>
                  <p className="mt-0.5" style={{ color: "var(--rz-success)" }}>
                    <strong>Try:</strong> {item.correction}
                  </p>
                  <p className="mt-1 text-xs" style={{ color: "var(--rz-text-muted)" }}>
                    {item.note}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            Useful Phrases for Next Time
          </h2>
          <ul className="space-y-2">
            {report.useful_phrases.map((phrase, idx) => (
              <li
                key={`${idx}-${phrase}`}
                className="rounded-lg px-3 py-2 text-sm font-medium"
                style={{
                  backgroundColor: "var(--rz-surface-muted)",
                  border: "1px solid var(--rz-border)",
                  color: "var(--rz-ink)",
                }}
              >
                {phrase}
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {turns && turns.length > 0 && (
        <Card className="space-y-3">
          <h2 className="text-base font-bold" style={{ color: "var(--rz-ink)" }}>
            Transcript
          </h2>
          <ul className="space-y-2 text-sm">
            {turns.map((t, idx) => (
              <li
                key={`${idx}-${t.created_at}`}
                className="rounded-lg px-3 py-2"
                style={{
                  backgroundColor: "var(--rz-surface-muted)",
                  color: "var(--rz-ink)",
                }}
              >
                <span
                  className="mr-2 text-xs font-bold uppercase"
                  style={{ color: "var(--rz-text-muted)" }}
                >
                  {t.speaker === "user" ? "You" : "Partner"}:
                </span>
                {t.text}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}

export function SimulationRoom({
  scenarioId,
  profileId,
  speechRecognitionLang = "de-DE",
  ttsVoiceLang = "de-DE",
  onExit,
  onOpenHistory,
}: SimulationRoomProps) {
  const socketRef = useRef<SimulationSocket | null>(null);
  const captureRef = useRef<VoiceCapture | null>(null);
  const speechRef = useRef<LiveSpeechRecognizer | null>(null);
  const speakerRef = useRef<BotSpeaker | null>(null);
  const ttsMutedRef = useRef(false);
  const micMutedRef = useRef(false);
  const nextIdRef = useRef(1);

  const [scenario, setScenario] = useState<SimulationScenario | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [mode, setMode] = useState<"briefing" | "live" | "report">("briefing");

  const [voiceInfo, setVoiceInfo] = useState<SessionVoiceInfo | null>(null);
  const [goals, setGoals] = useState<SimulationGoalState[]>([]);
  const [learnerTurns, setLearnerTurns] = useState(0);
  const [maxTurns, setMaxTurns] = useState(14);
  const [talkShare, setTalkShare] = useState<TalkShareSummary | null>(null);
  const [entries, setEntries] = useState<TranscriptEntry[]>([]);
  const [interimText, setInterimText] = useState("");
  const [textDraft, setTextDraft] = useState("");
  const [micState, setMicState] = useState<MicUiState>("idle");
  const [micMuted, setMicMuted] = useState(false);
  const [ttsMuted, setTtsMuted] = useState(false);
  const [activeBotSpeaking, setActiveBotSpeaking] = useState(false);
  const [wsError, setWsError] = useState<string | null>(null);
  const [hintIndex, setHintIndex] = useState(0);
  const [revealedHints, setRevealedHints] = useState<string[]>([]);
  const [endDialogOpen, setEndDialogOpen] = useState(false);
  const [reportData, setReportData] = useState<SimulationReportData | null>(null);

  useEffect(() => {
    ttsMutedRef.current = ttsMuted;
  }, [ttsMuted]);

  useEffect(() => {
    micMutedRef.current = micMuted;
  }, [micMuted]);

  useEffect(() => {
    const controller = new AbortController();
    setScenario(null);
    setLoadError(null);
    fetch(
      `/api/simulations/${encodeURIComponent(scenarioId)}?profile=${encodeURIComponent(profileId)}`,
      { signal: controller.signal, credentials: "include" },
    )
      .then(async (res) => {
        if (!res.ok) {
          let detail = "Could not load simulation scenario.";
          try {
            const body = (await res.json()) as { detail?: string };
            if (body.detail) detail = body.detail;
          } catch {
            // Keep default message.
          }
          throw new Error(detail);
        }
        return (await res.json()) as SimulationScenario;
      })
      .then((data) => {
        setScenario(data);
        setMaxTurns(data.max_learner_turns);
        setGoals(data.goals.map((g) => ({ ...g, achieved: false, evidence: "" })));
      })
      .catch((err: unknown) => {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        setLoadError(err instanceof Error ? err.message : "Could not load scenario.");
      });
    return () => controller.abort();
  }, [scenarioId, profileId]);

  function cleanupMedia() {
    speechRef.current?.stop();
    speechRef.current = null;
    void captureRef.current?.destroy();
    captureRef.current = null;
    speakerRef.current?.destroy();
    speakerRef.current = null;
    socketRef.current?.close();
    socketRef.current = null;
  }

  useEffect(() => {
    return () => cleanupMedia();
  }, []);

  function appendEntry(speaker: "partner" | "user", text: string) {
    const id = `sim-${nextIdRef.current++}`;
    setEntries((prev) => [...prev, { id, speaker, text }]);
  }

  async function initVoiceCapture() {
    if (captureRef.current) return;
    setMicState("starting");
    try {
      const { VoiceCapture: VoiceCaptureCtor } = await import("../lib/audio");
      const capture = new VoiceCaptureCtor();
      captureRef.current = capture;
      await capture.start({
        onSpeechStart: () => {
          setMicState("speaking");
        },
        onSpeechEnd: (wavBuffer) => {
          if (wavBuffer.byteLength > MAX_CLIENT_AUDIO_BYTES) {
            setWsError("Recording was too long; please try a shorter sentence.");
            setMicState("listening");
            return;
          }
          setMicState("thinking");
          socketRef.current?.sendAudio(wavBuffer);
        },
      });
      setMicState("listening");

      if (isSpeechRecognitionSupported()) {
        const recognizer = new LiveSpeechRecognizer({
          lang: speechRecognitionLang,
          onInterim: (text) => {
            setInterimText(text);
            socketRef.current?.sendInterim(text);
          },
        });
        speechRef.current = recognizer;
        recognizer.start();
      }
    } catch (err) {
      setWsError(classifyMicError(err));
      setMicState("unavailable");
    }
  }

  function handleBeginConversation() {
    if (!scenario) return;
    setWsError(null);
    setEntries([]);
    setRevealedHints([]);
    setHintIndex(0);
    setReportData(null);
    setMode("live");

    const speaker = new BotSpeaker({
      lang: ttsVoiceLang,
      onDrain: () => {
        setActiveBotSpeaking(false);
        if (captureRef.current && !micMutedRef.current) {
          void captureRef.current.resume();
          setMicState("listening");
        } else if (!captureRef.current) {
          setMicState("idle");
        } else {
          setMicState("muted");
        }
      },
    });
    speakerRef.current = speaker;

    const socket = new SimulationSocket();
    socketRef.current = socket;

    socket.connect(
      scenario.id,
      {
        onOpen: () => {
          socket.sendStart();
        },
        onMessage: (msg) => {
          if (msg.type === "state") {
            setLearnerTurns(msg.learner_turns);
            setMaxTurns(msg.max_turns);
            setGoals(msg.goals);
            if (msg.talk_share) setTalkShare(msg.talk_share);
            if (msg.voice_info) setVoiceInfo(msg.voice_info);
          } else if (msg.type === "user_final") {
            setInterimText("");
            appendEntry("user", msg.text);
          } else if (msg.type === "bot") {
            appendEntry("partner", msg.text);
            if (msg.speak && !ttsMutedRef.current && speakerRef.current) {
              setActiveBotSpeaking(true);
              setMicState("bot_speaking");
              void captureRef.current?.pause();
              speakerRef.current.enqueue({
                role: "partner",
                text: msg.text,
                audioUrl: msg.audio_url ?? null,
                onStart: () => {
                  setActiveBotSpeaking(true);
                },
              });
            } else {
              setMicState(captureRef.current ? "listening" : "idle");
            }
          } else if (msg.type === "sim_report") {
            cleanupMedia();
            setReportData(msg.data);
            setMode("report");
          } else if (msg.type === "error") {
            setWsError(msg.message);
            if (msg.code === "session_cap_reached" || msg.code === "forbidden") {
              setMode("briefing");
              cleanupMedia();
            } else {
              setMicState(captureRef.current ? "listening" : "idle");
            }
          }
        },
        onError: () => {
          setWsError("Connection error during simulation.");
        },
      },
      { profileId },
    );
  }

  function handleSendText(e: FormEvent) {
    e.preventDefault();
    const clean = textDraft.trim();
    if (!clean || !socketRef.current) return;
    setWsError(null);
    setTextDraft("");
    setMicState("thinking");
    socketRef.current.sendUserText(clean);
  }

  function handleRevealHint() {
    if (!scenario || !scenario.hints_enabled || scenario.hint_phrases.length === 0) {
      return;
    }
    const nextPhrase = scenario.hint_phrases[hintIndex % scenario.hint_phrases.length];
    if (nextPhrase && !revealedHints.includes(nextPhrase)) {
      setRevealedHints((prev) => [...prev, nextPhrase]);
    }
    setHintIndex((prev) => prev + 1);
  }

  function handleToggleMic() {
    if (!captureRef.current) {
      void initVoiceCapture();
      return;
    }
    if (micMuted) {
      void captureRef.current.resume();
      setMicMuted(false);
      setMicState("listening");
    } else {
      void captureRef.current.pause();
      setMicMuted(true);
      setMicState("muted");
    }
  }

  function handleConfirmEnd() {
    setEndDialogOpen(false);
    if (socketRef.current) {
      socketRef.current.sendEnd();
    } else {
      cleanupMedia();
      onExit();
    }
  }

  if (loadError) {
    return (
      <div className="space-y-4">
        <ErrorState message={loadError} />
        <Button variant="secondary" onClick={onExit}>
          Back to Simulations
        </Button>
      </div>
    );
  }

  if (!scenario) {
    return (
      <Card className="space-y-3">
        <Skeleton height={22} width="45%" />
        <Skeleton height={16} width="80%" />
        <Skeleton height={90} />
      </Card>
    );
  }

  if (mode === "report" && reportData) {
    return (
      <SimulationReportView
        report={reportData}
        onBack={onExit}
        onOpenHistory={onOpenHistory}
      />
    );
  }

  if (mode === "briefing") {
    return (
      <div className="rz-enter relative space-y-6">
        {scenarioId === "love" && <FloatingHeartsBackground />}
        <PageHeader
          badge={scenario.category}
          badgeTone="sim"
          title={scenario.title}
          description="Ungraded everyday conversation. Practise naturally at your own pace."
          actions={
            <Button variant="secondary" size="sm" onClick={onExit}>
              Back to Simulations
            </Button>
          }
        />

        {wsError && <ErrorState message={wsError} />}

        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Card className="space-y-4">
            <div>
              <h2 className="text-sm font-bold uppercase tracking-wide" style={{ color: "var(--rz-text-muted)" }}>
                Situation
              </h2>
              <p className="mt-1.5 text-sm leading-relaxed" style={{ color: "var(--rz-ink)" }}>
                {scenario.setting}
              </p>
            </div>
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div
                className="rounded-lg p-3"
                style={{ backgroundColor: "var(--rz-surface-muted)" }}
              >
                <p className="text-xs font-semibold" style={{ color: "var(--rz-text-muted)" }}>
                  Your partner
                </p>
                <p className="mt-0.5 font-semibold" style={{ color: "var(--rz-ink)" }}>
                  {scenario.persona_role}
                </p>
                <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
                  Register: {scenario.register}
                </p>
              </div>
              <div
                className="rounded-lg p-3"
                style={{ backgroundColor: "var(--rz-surface-muted)" }}
              >
                <p className="text-xs font-semibold" style={{ color: "var(--rz-text-muted)" }}>
                  Your role
                </p>
                <p className="mt-0.5 font-semibold" style={{ color: "var(--rz-ink)" }}>
                  {scenario.learner_role}
                </p>
                <p className="text-xs" style={{ color: "var(--rz-text-secondary)" }}>
                  ~{scenario.estimated_minutes} min · {scenario.difficulty}
                </p>
              </div>
            </div>
          </Card>

          <Card className="space-y-3">
            <h2 className="text-sm font-bold uppercase tracking-wide" style={{ color: "var(--rz-text-muted)" }}>
              Conversation Goals
            </h2>
            <ul className="space-y-2 text-sm">
              {scenario.goals.map((goal) => (
                <li
                  key={goal.id}
                  className="flex items-start gap-2 rounded-lg px-3 py-2"
                  style={{
                    backgroundColor: "var(--rz-surface-muted)",
                    color: "var(--rz-ink)",
                  }}
                >
                  <span aria-hidden="true" style={{ color: "var(--rz-brand-text)" }}>
                    ○
                  </span>
                  <span>{goal.label}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>

        {scenario.hints_enabled && scenario.hint_phrases.length > 0 && (
          <Card className="space-y-2">
            <h2 className="text-sm font-bold uppercase tracking-wide" style={{ color: "var(--rz-text-muted)" }}>
              Preview Phrases (Optional)
            </h2>
            <div className="flex flex-wrap gap-2">
              {scenario.hint_phrases.slice(0, 3).map((phrase) => (
                <Badge key={phrase} tone="neutral">
                  {phrase}
                </Badge>
              ))}
            </div>
          </Card>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
            Practice conversation only — no points, no pass or fail.
          </p>
          <Button variant="primary" onClick={handleBeginConversation}>
            Begin conversation
          </Button>
        </div>
      </div>
    );
  }

  const botVisualState = activeBotSpeaking
    ? "speaking"
    : micState === "thinking"
      ? "thinking"
      : micState === "listening" || micState === "speaking"
        ? "listening"
        : "idle";

  const userSharePct =
    talkShare?.overall_user_share != null
      ? Math.round(talkShare.overall_user_share * 100)
      : null;

  return (
    <div className="rz-enter relative space-y-5">
      {scenarioId === "love" && <FloatingHeartsBackground />}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone="sim">{scenario.category}</Badge>
            <Badge tone="neutral">
              Turn {learnerTurns} / {maxTurns}
            </Badge>
            {userSharePct !== null && (
              <Badge tone="neutral">You spoke {userSharePct}%</Badge>
            )}
          </div>
          <h1 className="mt-1 text-xl font-bold" style={{ color: "var(--rz-ink)" }}>
            {scenario.title}
          </h1>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => socketRef.current?.sendRepeat()}
          >
            Repeat
          </Button>
          {isSpeechSynthesisSupported() && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setTtsMuted((prev) => !prev)}
            >
              {ttsMuted ? "Unmute audio" : "Mute audio"}
            </Button>
          )}
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setEndDialogOpen(true)}
          >
            End conversation
          </Button>
        </div>
      </div>

      <ProgressBar
        value={learnerTurns}
        max={maxTurns}
        label="Conversation progress"
      />

      {wsError && <ErrorState message={wsError} />}

      <AnimatedExamStage
        mode="simulation"
        personaRoleLabel={`${scenario.persona_role} (${scenario.register})`}
        voiceInfo={voiceInfo}
        activeRole={activeBotSpeaking ? "partner" : null}
        botState={botVisualState}
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card className="space-y-3">
            <Transcript
              entries={entries}
              interimText={interimText}
              partnerName={voiceInfo?.partner.name ?? scenario.persona_role}
            />
          </Card>

          <Card className="space-y-3">
            <form onSubmit={handleSendText} className="flex flex-wrap gap-2">
              <label htmlFor="sim-text-input" className="sr-only">
                Type your reply
              </label>
              <input
                id="sim-text-input"
                type="text"
                value={textDraft}
                onChange={(e) => setTextDraft(e.target.value)}
                placeholder="Type your reply in the target language..."
                className="rz-input flex-1"
              />
              <Button type="submit" variant="primary" disabled={!textDraft.trim()}>
                Send
              </Button>
              <Button
                type="button"
                variant="secondary"
                onClick={handleToggleMic}
              >
                {!captureRef.current
                  ? "Use microphone"
                  : micMuted
                    ? "Unmute mic"
                    : "Mute mic"}
              </Button>
            </form>
            <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
              Mic status: <strong>{micState}</strong>
            </p>
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="space-y-3">
            <h2
              className="text-sm font-bold uppercase tracking-wide"
              style={{ color: "var(--rz-text-muted)" }}
            >
              Goals
            </h2>
            <ul className="space-y-2 text-xs">
              {goals.map((g) => (
                <li
                  key={g.id}
                  className="flex items-start justify-between gap-2 rounded-lg p-2.5"
                  style={{
                    backgroundColor: "var(--rz-surface-muted)",
                    border: "1px solid var(--rz-border)",
                  }}
                >
                  <span style={{ color: "var(--rz-ink)" }}>{g.label}</span>
                  <Badge tone={g.achieved ? "success" : "neutral"}>
                    {g.achieved ? "Done" : "Open"}
                  </Badge>
                </li>
              ))}
            </ul>
          </Card>

          {scenario.hints_enabled && scenario.hint_phrases.length > 0 && (
            <Card className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <h2
                  className="text-sm font-bold uppercase tracking-wide"
                  style={{ color: "var(--rz-text-muted)" }}
                >
                  Helpful Phrases
                </h2>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={handleRevealHint}
                >
                  Help me
                </Button>
              </div>
              {revealedHints.length === 0 ? (
                <p className="text-xs" style={{ color: "var(--rz-text-muted)" }}>
                  Stuck? Click “Help me” to reveal a phrase locally. No extra AI request is made.
                </p>
              ) : (
                <ul className="space-y-1.5 text-xs">
                  {revealedHints.map((h) => (
                    <li
                      key={h}
                      className="rounded-lg px-2.5 py-2 font-medium"
                      style={{
                        backgroundColor: "var(--rz-surface-muted)",
                        color: "var(--rz-ink)",
                      }}
                    >
                      {h}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          )}
        </div>
      </div>

      <Dialog
        open={endDialogOpen}
        onOpenChange={setEndDialogOpen}
        title="End this conversation?"
        description="We will save your transcript and show an ungraded practice summary of your goals and useful phrases."
      >
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => setEndDialogOpen(false)}>
            Keep talking
          </Button>
          <Button variant="primary" onClick={handleConfirmEnd}>
            End and see summary
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
