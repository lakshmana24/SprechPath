import { FormEvent, useEffect, useRef, useState } from "react";
import { classifyMicError, VoiceCapture } from "../lib/audio";
import {
  BotSpeaker,
  isSpeechRecognitionSupported,
  isSpeechSynthesisSupported,
  LiveSpeechRecognizer,
} from "../lib/speech";
import {
  ExamCard,
  ExamPart,
  ExamProgress,
  ExamReportData,
  ExamSocket,
  SessionVoiceInfo,
  TalkShareSummary,
  TranscriptEntry,
} from "../lib/ws";
import { Cards } from "./Cards";
import { Transcript } from "./Transcript";
import { AnimatedExamStage } from "./ui/AnimatedExamStage";
import { BotAvatar, MicWaveform, ProgressBar } from "./ui/MotionPrimitives";

interface ExamRoomProps {
  onExitLobby: () => void;
  onReportReady: (report: ExamReportData, sessionId: string | null) => void;
  mockId?: string | null;
  onMockComplete?: () => void;
  profileId?: string | null;
  speechRecognitionLang?: string;
  ttsVoiceLang?: string;
}

type MicUiState =
  | "starting"
  | "listening"
  | "speaking"
  | "thinking"
  | "bot_speaking"
  | "muted"
  | "unavailable";

const PART_LABELS: Record<ExamPart, string> = {
  LOBBY: "Connecting...",
  INTRO: "Introduction — Vorstellung",
  TEIL1: "Teil 1 — Ask & Answer",
  TEIL2: "Teil 2 — Tell About a Topic",
  TEIL3: "Teil 3 — Plan Together",
  FINISHED: "Exam Finished",
  REPORT: "Report Ready",
};

const MIC_STATE_META: Record<
  MicUiState,
  { label: string; badgeClass: string }
> = {
  starting: {
    label: "Mic starting...",
    badgeClass: "border-slate-300 bg-slate-100 text-slate-700",
  },
  listening: {
    label: "Listening (speak German)",
    badgeClass: "border-emerald-300 bg-emerald-50 text-emerald-900",
  },
  speaking: {
    label: "Recording speech...",
    badgeClass: "border-sky-400 bg-sky-50 text-sky-900",
  },
  thinking: {
    label: "Transcribing & thinking...",
    badgeClass: "border-amber-300 bg-amber-50 text-amber-900",
  },
  bot_speaking: {
    label: "Bot speaking (mic muted)",
    badgeClass: "border-indigo-300 bg-indigo-50 text-indigo-900",
  },
  muted: {
    label: "Mic muted",
    badgeClass: "border-slate-300 bg-slate-100 text-slate-700",
  },
  unavailable: {
    label: "Mic unavailable (text fallback)",
    badgeClass: "border-rose-300 bg-rose-50 text-rose-900",
  },
};

const MAX_CLIENT_AUDIO_BYTES = 1572864;

function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function ExamRoom({
  onExitLobby,
  onReportReady,
  mockId = null,
  onMockComplete,
  profileId = null,
  speechRecognitionLang = "de-DE",
  ttsVoiceLang = "de-DE",
}: ExamRoomProps) {
  const socketRef = useRef<ExamSocket | null>(null);
  const captureRef = useRef<VoiceCapture | null>(null);
  const speechRef = useRef<LiveSpeechRecognizer | null>(null);
  const speakerRef = useRef<BotSpeaker | null>(null);
  const speechEndedAtRef = useRef<number | null>(null);
  const ttsMutedRef = useRef(false);
  const startedRef = useRef(false);
  const nextIdRef = useRef(1);
  const onMockCompleteRef = useRef(onMockComplete);

  useEffect(() => {
    onMockCompleteRef.current = onMockComplete;
  }, [onMockComplete]);

  const [part, setPart] = useState<ExamPart>("LOBBY");
  const [card, setCard] = useState<ExamCard>(null);
  const [progress, setProgress] = useState<ExamProgress>({});
  const [talkShare, setTalkShare] = useState<TalkShareSummary | null>(null);
  const [readyReport, setReadyReport] = useState<{
    data: ExamReportData;
    sessionId: string | null;
  } | null>(null);
  const [entries, setEntries] = useState<TranscriptEntry[]>([]);
  const [interimText, setInterimText] = useState("");
  const [draftText, setDraftText] = useState("");
  const [waitingBot, setWaitingBot] = useState(true);
  const [userSpeaking, setUserSpeaking] = useState(false);
  const [botSpeaking, setBotSpeaking] = useState(false);
  const [activeBotRole, setActiveBotRole] = useState<"examiner" | "partner" | null>(
    null,
  );
  const [micMuted, setMicMuted] = useState(false);
  const [ttsMuted, setTtsMuted] = useState(false);
  const [missingGermanVoice, setMissingGermanVoice] = useState(false);
  const [voiceInfo, setVoiceInfo] = useState<SessionVoiceInfo | null>(null);
  const [ttsFallbackNotice, setTtsFallbackNotice] = useState<string | null>(
    null,
  );
  const [lastLatencyMs, setLastLatencyMs] = useState<number | null>(null);
  const [micReady, setMicReady] = useState(false);
  const [micLevels, setMicLevels] = useState<number[]>([]);
  const [micError, setMicError] = useState<string | null>(null);
  const [micRetryKey, setMicRetryKey] = useState(0);
  const [reconnectKey, setReconnectKey] = useState(0);
  const [connectionDropped, setConnectionDropped] = useState(false);
  const [seatBlocked, setSeatBlocked] = useState(false);
  const [showTextFallback, setShowTextFallback] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  const speechPreviewSupported = isSpeechRecognitionSupported();
  const ttsSupported = isSpeechSynthesisSupported();
  const isFinished = part === "FINISHED" || part === "REPORT";

  useEffect(() => {
    ttsMutedRef.current = ttsMuted;
  }, [ttsMuted]);

  function appendEntry(speaker: TranscriptEntry["speaker"], text: string) {
    const id = `msg-${nextIdRef.current++}`;
    setEntries((prev) => [...prev, { id, speaker, text }]);
  }

  function recordReplyLatency(eventName: string) {
    if (speechEndedAtRef.current === null) {
      return;
    }
    const latencyMs = Math.round(performance.now() - speechEndedAtRef.current);
    speechEndedAtRef.current = null;
    setLastLatencyMs(latencyMs);
    socketRef.current?.sendMetrics(eventName, latencyMs);
  }

  useEffect(() => {
    const timer = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const speaker = new BotSpeaker({
      lang: ttsVoiceLang,
      onDrain: () => {
        setBotSpeaking(false);
        setActiveBotRole(null);
      },
      onVoicesReady: (hasGerman) => {
        setMissingGermanVoice(!hasGerman);
      },
      onAudioFallback: (reason) => {
        setTtsFallbackNotice(reason);
      },
    });
    speakerRef.current = speaker;

    const socket = new ExamSocket();
    socketRef.current = socket;
    startedRef.current = false;

    const connectTimer = window.setTimeout(() => {
      socket.connect(
        {
          onMessage(msg) {
            if (msg.type === "state") {
              setConnectionDropped(false);
              setSeatBlocked(false);
              setPart(msg.part);
              setCard(msg.card);
              setProgress(msg.progress ?? {});
              if (msg.talk_share) {
                setTalkShare(msg.talk_share);
              }
              if (msg.voice_info) {
                setVoiceInfo(msg.voice_info);
                setTtsFallbackNotice(msg.voice_info.fallback_reason ?? null);
              }
              if (msg.part === "LOBBY" && !startedRef.current) {
                startedRef.current = true;
                setWaitingBot(true);
                socket.sendStart();
              } else {
                setWaitingBot(false);
              }
              return;
            }

            if (msg.type === "user_final") {
              setInterimText("");
              appendEntry("user", msg.text);
              return;
            }

            if (msg.type === "bot") {
              appendEntry(msg.role, msg.text);
              setWaitingBot(false);
              const hasAudioUrl = Boolean(msg.audio_url);
              if (
                msg.speak &&
                !ttsMutedRef.current &&
                (hasAudioUrl || isSpeechSynthesisSupported())
              ) {
                setBotSpeaking(true);
                setActiveBotRole((prev) => prev ?? msg.role);
                speaker.enqueue({
                  role: msg.role,
                  text: msg.text,
                  audioUrl: msg.audio_url ?? null,
                  onStart: () => {
                    setActiveBotRole(msg.role);
                    recordReplyLatency("bot_reply_start");
                  },
                });
              } else {
                setActiveBotRole(null);
                recordReplyLatency("bot_text_reply");
              }
              return;
            }

            if (msg.type === "report") {
              setWaitingBot(false);
              setActiveBotRole(null);
              if (onMockCompleteRef.current) {
                speakerRef.current?.cancel();
                setBotSpeaking(false);
                onMockCompleteRef.current();
                return;
              }
              setReadyReport({ data: msg.data, sessionId: msg.session_id });
              return;
            }

            if (msg.type === "error") {
              setError(msg.message);
              setWaitingBot(false);
              setUserSpeaking(false);
              speechEndedAtRef.current = null;
              if (msg.code === "stt_error" || msg.code === "stt_unavailable") {
                setShowTextFallback(true);
              }
              if (msg.code === "unauthorized" || msg.code === "session_cap_reached") {
                setSeatBlocked(true);
                setConnectionDropped(true);
              }
            }
          },
          onError() {
            setError("WebSocket connection error. Check that the backend server is running.");
            setConnectionDropped(true);
            setWaitingBot(false);
            setUserSpeaking(false);
          },
          onClose(event) {
            if (event.code !== 1000) {
              setError((prev) => prev || "Connection closed unexpectedly.");
              setConnectionDropped(true);
            }
            speaker.cancel();
            setBotSpeaking(false);
            setActiveBotRole(null);
            setUserSpeaking(false);
            setWaitingBot(false);
          },
        },
        { mockId, profileId },
      );
    }, 25);

    return () => {
      window.clearTimeout(connectTimer);
      speaker.destroy();
      speakerRef.current = null;
      socket.close();
      socketRef.current = null;
    };
  }, [reconnectKey, mockId, profileId, ttsVoiceLang]);

  useEffect(() => {
    let cancelled = false;
    const capture = new VoiceCapture();
    const speech = new LiveSpeechRecognizer({
      lang: speechRecognitionLang,
      onInterim: (text) => {
        if (cancelled) {
          return;
        }
        setInterimText(text);
        if (text) {
          socketRef.current?.sendInterim(text);
        }
      },
    });
    captureRef.current = capture;
    speechRef.current = speech;

    async function startVoiceInput() {
      try {
        await capture.start({
          onSpeechStart: () => {
            if (!cancelled) {
              setUserSpeaking(true);
              setError(null);
            }
          },
          onSpeechEnd: (wavBuffer) => {
            if (cancelled) {
              return;
            }
            setUserSpeaking(false);
            if (wavBuffer.byteLength > MAX_CLIENT_AUDIO_BYTES) {
              setError(
                "Recording was too long (> 1.5 MB). Please keep turns under 45 seconds.",
              );
              return;
            }
            speechEndedAtRef.current = performance.now();
            setWaitingBot(true);
            socketRef.current?.sendAudio(wavBuffer);
          },
          onVADMisfire: () => {
            if (!cancelled) {
              setUserSpeaking(false);
            }
          },
          onAudioLevels: (levels) => {
            if (!cancelled) {
              setMicLevels(levels);
            }
          },
        });
        if (!cancelled) {
          setMicReady(true);
          setMicError(null);
          if (speechPreviewSupported) {
            speech.start();
          }
        }
      } catch (err) {
        if (!cancelled) {
          setMicReady(false);
          setMicError(classifyMicError(err));
          setShowTextFallback(true);
        }
      }
    }

    void startVoiceInput();

    return () => {
      cancelled = true;
      speech.stop();
      speechRef.current = null;
      void capture.destroy();
      captureRef.current = null;
    };
  }, [speechPreviewSupported, micRetryKey, speechRecognitionLang]);

  useEffect(() => {
    const shouldMute =
      micMuted ||
      waitingBot ||
      botSpeaking ||
      connectionDropped ||
      part === "LOBBY" ||
      isFinished;
    const capture = captureRef.current;
    const speech = speechRef.current;
    if (!capture || !micReady) {
      return;
    }
    if (shouldMute) {
      void capture.pause();
      speech?.pause();
      setUserSpeaking(false);
    } else {
      void capture.resume();
      speech?.resume();
    }
  }, [
    micMuted,
    waitingBot,
    botSpeaking,
    connectionDropped,
    part,
    isFinished,
    micReady,
  ]);

  function handleReconnect() {
    speakerRef.current?.cancel();
    setBotSpeaking(false);
    setError(null);
    setConnectionDropped(false);
    setSeatBlocked(false);
    setPart("LOBBY");
    setCard(null);
    setProgress({});
    setEntries([]);
    setInterimText("");
    setVoiceInfo(null);
    setTtsFallbackNotice(null);
    setReadyReport(null);
    setElapsedSeconds(0);
    setWaitingBot(true);
    setReconnectKey((prev) => prev + 1);
  }

  function handleToggleTtsMute() {
    setTtsMuted((prev) => {
      const next = !prev;
      if (next) {
        speakerRef.current?.cancel();
        setBotSpeaking(false);
      }
      return next;
    });
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const clean = draftText.trim();
    if (!clean || waitingBot || isFinished) {
      return;
    }
    setError(null);
    speechEndedAtRef.current = performance.now();
    setWaitingBot(true);
    setDraftText("");
    socketRef.current?.sendUserText(clean);
  }

  const micUiState: MicUiState = (() => {
    if (micError) {
      return "unavailable";
    }
    if (!micReady) {
      return "starting";
    }
    if (botSpeaking) {
      return "bot_speaking";
    }
    if (waitingBot) {
      return "thinking";
    }
    if (micMuted) {
      return "muted";
    }
    if (userSpeaking) {
      return "speaking";
    }
    return "listening";
  })();

  const progressLabel = (() => {
    if (part === "TEIL1" && progress.card_index && progress.total_cards) {
      return `Card ${progress.card_index} of ${progress.total_cards}`;
    }
    if (part === "TEIL2" && progress.total_followups !== undefined) {
      return `Follow-ups: ${progress.followups_asked ?? 0}/${progress.total_followups}`;
    }
    if (part === "TEIL3" && progress.max_turns !== undefined) {
      return `Exchanges: ${progress.turns_completed ?? 0}/${progress.max_turns}`;
    }
    return null;
  })();

  const allPiperActive =
    voiceInfo?.examiner.tts_mode === "piper" &&
    voiceInfo?.partner.tts_mode === "piper" &&
    !ttsFallbackNotice;

  const micMeta = MIC_STATE_META[micUiState];
  const examStepIndex =
    part === "INTRO"
      ? 1
      : part === "TEIL1"
        ? 2
        : part === "TEIL2"
          ? 3
          : part === "TEIL3"
            ? 4
            : part === "FINISHED" || part === "REPORT"
              ? 4
              : 0;
  const botAvatarState: "listening" | "thinking" | "speaking" | "idle" =
    botSpeaking
      ? "speaking"
      : waitingBot
        ? "thinking"
        : isFinished || part === "LOBBY"
          ? "idle"
          : "listening";

  return (
    <section className="mt-6 space-y-5" aria-label="Exam room">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-900 px-5 py-4 text-white">
        <div>
          <p className="text-xs font-medium uppercase tracking-wider text-slate-300">
            Current Part
          </p>
          <h2 className="text-lg font-semibold">{PART_LABELS[part]}</h2>
        </div>

        <div className="flex flex-wrap items-center gap-3 text-xs">
          {progressLabel && (
            <span className="rounded-full bg-slate-800 px-3 py-1 font-medium text-slate-100">
              {progressLabel}
            </span>
          )}
          {lastLatencyMs !== null && (
            <span className="rounded-full bg-slate-800 px-3 py-1 font-mono text-slate-200">
              Reply: {lastLatencyMs} ms
            </span>
          )}
          <span className="rounded-full bg-slate-800 px-3 py-1 font-mono text-slate-100">
            {formatDuration(elapsedSeconds)}
          </span>
          <span
            role="status"
            aria-live="polite"
            className="rounded-full bg-slate-700 px-3 py-1 font-medium text-slate-100"
          >
            {botSpeaking
              ? "Bot speaking"
              : waitingBot
                ? "Thinking..."
                : isFinished
                  ? "Complete"
                  : "Your turn"}
          </span>
        </div>
      </div>

      {!speechPreviewSupported && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          Live grey preview is unavailable in this browser (Chrome or Edge gives
          the best experience). Your spoken audio is still transcribed accurately
          after each sentence.
        </div>
      )}

      {ttsFallbackNotice && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          {ttsFallbackNotice}
        </div>
      )}

      {voiceInfo && !ttsFallbackNotice && voiceInfo.examiner.tts_mode === "piper" && (
        <div className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs text-slate-700">
          <strong>Session voices (seed {voiceInfo.seed}):</strong> Examiner{" "}
          {voiceInfo.examiner.name} ({voiceInfo.examiner.voice ?? "browser"}) ·
          Partner {voiceInfo.partner.name} (
          {voiceInfo.partner.voice ?? "browser"})
        </div>
      )}

      {!allPiperActive && (!ttsSupported || missingGermanVoice) && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-900">
          {!ttsSupported
            ? "Browser speech output is unavailable here; bot replies are shown in the transcript."
            : "No German (de-DE) system voice was detected; browser fallback will use your system default voice."}
        </div>
      )}

      {micError && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <span>{micError}</span>
          <button
            type="button"
            onClick={() => {
              setMicError(null);
              setMicRetryKey((prev) => prev + 1);
            }}
            className="rounded-lg border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-900 hover:bg-rose-100 focus:outline-none focus:ring-2 focus:ring-rose-400"
          >
            Retry microphone
          </button>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-800"
        >
          <span>{error}</span>
          {connectionDropped && !isFinished && (
            <div className="flex flex-wrap gap-2">
              {!seatBlocked && (
                <button
                  type="button"
                  onClick={handleReconnect}
                  className="rounded-lg bg-slate-900 px-3 py-1 text-xs font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500"
                >
                  Reconnect &amp; start new exam
                </button>
              )}
              <button
                type="button"
                onClick={onExitLobby}
                className="rounded-lg border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-900 hover:bg-rose-100 focus:outline-none focus:ring-2 focus:ring-rose-400"
              >
                Back to lobby
              </button>
            </div>
          )}
        </div>
      )}

      {mockId ? (
        <AnimatedExamStage
          voiceInfo={voiceInfo}
          activeRole={activeBotRole}
          botState={botAvatarState}
        />
      ) : null}

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {!mockId ? (
          <BotAvatar
            state={botAvatarState}
            speakerLabel={
              voiceInfo
                ? `${voiceInfo.examiner.name} & ${voiceInfo.partner.name}`
                : "Examiner & Partner"
            }
          />
        ) : (
          <div className="flex flex-col justify-center rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs text-slate-700">
            <span className="font-semibold text-slate-900">
              Full Mock Voice Stage Active
            </span>
            <span className="mt-0.5 text-slate-600">
              Examiner and Partner animations match their randomly assigned{" "}
              {voiceInfo?.examiner.gender ?? "voice"} /{" "}
              {voiceInfo?.partner.gender ?? "voice"} voices.
            </span>
          </div>
        )}
        <div className="flex flex-col justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3">
          <ProgressBar
            value={examStepIndex}
            max={4}
            label="Speaking Exam Progress"
          />
          <MicWaveform
            levels={micLevels}
            active={
              micReady &&
              !micMuted &&
              !waitingBot &&
              !botSpeaking &&
              !isFinished
            }
            label={
              micUiState === "speaking" ? "Live mic input" : micMeta.label
            }
          />
        </div>
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-6">
          <Cards key={part} part={part} card={card} talkShare={talkShare} />
        </div>
        <div className="min-w-0 lg:col-span-6">
          <Transcript
            entries={entries}
            interimText={interimText}
            partnerName={voiceInfo?.partner.name}
          />
        </div>
      </div>

      {!isFinished ? (
        <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <span
                role="status"
                aria-live="polite"
                className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${micMeta.badgeClass}`}
              >
                {micMeta.label}
              </span>

              <button
                type="button"
                disabled={!micReady}
                onClick={() => setMicMuted((prev) => !prev)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400 disabled:opacity-50"
              >
                {micMuted ? "Unmute mic" : "Mute mic"}
              </button>

              <button
                type="button"
                onClick={handleToggleTtsMute}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
              >
                {ttsMuted ? "Audio out: Muted" : "Audio out: On"}
              </button>

              <button
                type="button"
                onClick={() => setShowTextFallback((prev) => !prev)}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
              >
                {showTextFallback ? "Hide text input" : "Type instead"}
              </button>
            </div>
          </div>

          {showTextFallback && (
            <form
              onSubmit={handleSubmit}
              className="flex flex-col gap-3 sm:flex-row"
            >
              <label htmlFor="exam-text-input" className="sr-only">
                Type your German response
              </label>
              <input
                id="exam-text-input"
                type="text"
                value={draftText}
                onChange={(e) => setDraftText(e.target.value)}
                disabled={waitingBot || connectionDropped || part === "LOBBY"}
                placeholder="Type your German answer or question..."
                maxLength={1000}
                className="flex-1 rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-slate-700 focus:outline-none focus:ring-2 focus:ring-slate-400 disabled:bg-slate-100"
              />
              <button
                type="submit"
                disabled={
                  waitingBot ||
                  connectionDropped ||
                  part === "LOBBY" ||
                  !draftText.trim()
                }
                className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500 disabled:cursor-not-allowed disabled:opacity-50"
              >
                Send
              </button>
            </form>
          )}

          <div className="flex flex-wrap items-center gap-2.5 pt-1">
            <button
              type="button"
              disabled={waitingBot || connectionDropped || part === "LOBBY"}
              onClick={() => socketRef.current?.sendRepeat()}
              className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400 disabled:opacity-50"
            >
              I need a repeat
            </button>
            <button
              type="button"
              disabled={waitingBot || connectionDropped || part === "LOBBY"}
              onClick={() => {
                setWaitingBot(true);
                socketRef.current?.sendSkipCard();
              }}
              className="rounded-lg border border-slate-300 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400 disabled:opacity-50"
            >
              Skip card
            </button>
            <button
              type="button"
              disabled={connectionDropped || part === "LOBBY"}
              onClick={() => {
                speakerRef.current?.cancel();
                setBotSpeaking(false);
                setActiveBotRole(null);
                setWaitingBot(true);
                socketRef.current?.sendEnd();
              }}
              className="ml-auto rounded-lg border border-rose-300 bg-rose-50 px-3.5 py-1.5 text-xs font-medium text-rose-800 hover:bg-rose-100 focus:outline-none focus:ring-2 focus:ring-rose-400 disabled:opacity-50"
            >
              End exam
            </button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap items-center justify-end gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          {!readyReport ? (
            <span className="mr-auto text-sm text-slate-600">
              Generating your practice feedback report...
            </span>
          ) : (
            <button
              type="button"
              onClick={() => {
                speakerRef.current?.cancel();
                onReportReady(readyReport.data, readyReport.sessionId);
              }}
              className="rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus:outline-none focus:ring-2 focus:ring-slate-500"
            >
              View feedback report
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              speakerRef.current?.cancel();
              onExitLobby();
            }}
            className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-800 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-slate-400"
          >
            Back to lobby
          </button>
        </div>
      )}
    </section>
  );
}
