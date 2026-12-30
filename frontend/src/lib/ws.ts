export type ExamPart =
  | "LOBBY"
  | "INTRO"
  | "TEIL1"
  | "TEIL2"
  | "TEIL3"
  | "FINISHED"
  | "REPORT";

export interface ScheduleSlot {
  time: string;
  activity: string;
  free: boolean;
}

export interface IntroCard {
  title: string;
  prompts: string[];
}

export interface Teil1Card {
  theme: string;
  user_cards: string[];
  active_card_index: number;
  subphase: "user_ask" | "user_answer";
}

export interface Teil2Card {
  prompt: string;
  keywords: string[];
}

export interface Teil3Card {
  title: string;
  situation: string;
  user_schedule: ScheduleSlot[];
}

export type ExamCard = IntroCard | Teil1Card | Teil2Card | Teil3Card | null;

export interface PartTalkShare {
  user_words: number;
  bot_words: number;
  user_share: number | null;
  low_talk_share: boolean;
}

export interface TalkShareSummary {
  parts: Record<string, PartTalkShare>;
  overall_user_words: number;
  overall_bot_words: number;
  overall_user_share: number | null;
  threshold: number;
}

export interface ExamProgress {
  card_index?: number;
  total_cards?: number;
  subphase?: string;
  followups_asked?: number;
  total_followups?: number;
  turns_completed?: number;
  max_turns?: number;
}

export interface TranscriptEntry {
  id: string;
  speaker: "examiner" | "partner" | "user";
  text: string;
}

export interface RubricDisplay {
  score: number | null;
  reason: string;
  examples: string[];
}

export interface PronunciationDisplay {
  score: null;
  text: string;
}

export interface MistakeItem {
  mistake: string;
  correction: string;
  note: string;
}

export interface ExamReportData {
  disclaimer: string;
  task_fulfilment: RubricDisplay;
  language: RubricDisplay;
  pronunciation: PronunciationDisplay;
  mistakes: MistakeItem[];
  phrases_to_practise: string[];
  talk_share: TalkShareSummary;
  low_talk_share_flagged: boolean;
  low_talk_share_note: string | null;
  generated_by_model: string;
}

export interface SessionSummaryItem {
  id: string;
  display_name: string;
  started_at: string;
  ended_at: string | null;
  status: string;
  has_report: boolean;
}

export interface StoredTurnItem {
  part: string;
  speaker: "user" | "examiner" | "partner";
  text: string;
  source: string;
  created_at: string;
}

export interface SessionReportRecord {
  session: {
    id: string;
    kind?: "exam" | "simulation";
    scenario_id?: string | null;
    display_name: string;
    started_at: string;
    ended_at: string | null;
    status: string;
  };
  report: ExamReportData | SimulationReportData | null;
  turns: StoredTurnItem[];
}

export interface SessionVoiceRoleInfo {
  tts_mode: "piper" | "browser";
  voice: string | null;
  name: string;
  gender: "female" | "male" | "unknown";
}

export interface SessionVoiceInfo {
  seed: number;
  examiner: SessionVoiceRoleInfo;
  partner: SessionVoiceRoleInfo;
  fallback_reason: string | null;
}

export type ServerMessage =
  | {
    type: "state";
    part: ExamPart;
    card: ExamCard;
    progress: ExamProgress;
    talk_share?: TalkShareSummary;
    voice_info?: SessionVoiceInfo;
  }
  | { type: "user_final"; text: string }
  | {
    type: "bot";
    role: "examiner" | "partner";
    text: string;
    speak: boolean;
    audio_url?: string | null;
  }
  | { type: "report"; session_id: string | null; data: ExamReportData }
  | { type: "error"; code: string; message: string };

export interface ExamSocketHandlers {
  onOpen?: () => void;
  onMessage: (message: ServerMessage) => void;
  onClose?: (event: CloseEvent) => void;
  onError?: () => void;
}

export class ExamSocket {
  private ws: WebSocket | null = null;
  private disposed = false;

  connect(
    handlers: ExamSocketHandlers,
    options?: { mockId?: string | null; profileId?: string | null },
  ): void {
    this.disposed = false;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const params = new URLSearchParams();
    if (options?.mockId) {
      params.set("mock_id", options.mockId);
    }
    if (options?.profileId) {
      params.set("profile", options.profileId);
    }
    const qs = params.toString();
    const url = `${protocol}//${window.location.host}/ws/exam${qs ? `?${qs}` : ""}`;
    const socket = new WebSocket(url);
    this.ws = socket;

    socket.onopen = () => {
      if (this.disposed || this.ws !== socket) {
        socket.close(1000, "client closed");
        return;
      }
      handlers.onOpen?.();
    };
    socket.onmessage = (event) => {
      if (this.disposed || this.ws !== socket || typeof event.data !== "string") {
        return;
      }
      try {
        const parsed = JSON.parse(event.data) as ServerMessage;
        handlers.onMessage(parsed);
      } catch {
        handlers.onMessage({
          type: "error",
          code: "parse_error",
          message: "Received an unreadable response from the server.",
        });
      }
    };
    socket.onerror = () => {
      if (this.disposed || this.ws !== socket) {
        return;
      }
      handlers.onError?.();
    };
    socket.onclose = (event) => {
      if (this.disposed || this.ws !== socket) {
        return;
      }
      handlers.onClose?.(event);
    };
  }

  sendStart(): void {
    this.sendJson({ type: "start" });
  }

  sendUserText(text: string): void {
    this.sendJson({ type: "user_text", text });
  }

  sendAudio(wavBuffer: ArrayBuffer): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(wavBuffer);
    }
  }

  sendInterim(text: string): void {
    this.sendJson({ type: "interim", text });
  }

  sendMetrics(event: string, latencyMs: number): void {
    this.sendJson({ type: "metrics", event, latency_ms: latencyMs });
  }

  sendRepeat(): void {
    this.sendJson({ type: "repeat" });
  }

  sendSkipCard(): void {
    this.sendJson({ type: "skip_card" });
  }

  sendEnd(): void {
    this.sendJson({ type: "end" });
  }

  close(): void {
    this.disposed = true;
    const socket = this.ws;
    this.ws = null;
    if (!socket) {
      return;
    }

    socket.onmessage = null;
    socket.onerror = null;
    socket.onclose = null;

    if (socket.readyState === WebSocket.OPEN) {
      socket.onopen = null;
      socket.close(1000, "client closed");
    } else if (socket.readyState === WebSocket.CONNECTING) {
      // Wait for handshake completion before closing so dev StrictMode doesn't fire onerror.
      socket.onopen = () => {
        socket.onopen = null;
        socket.close(1000, "client closed");
      };
    }
  }

  private sendJson(payload: Record<string, unknown>): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }
}

export type ModuleName = "lesen" | "hoeren" | "schreiben";
export type AttemptMode = "practice" | "exam" | "mock";

export interface ModuleSetSummary {
  set_id: string;
  approved_items: number;
  total_items: number;
  expected_items: number;
  complete: boolean;
  available_teile: number[];
}

export interface ModulesResponse {
  modules: Record<ModuleName, ModuleSetSummary[]>;
  allow_unapproved: boolean;
}

export interface LesenChoicePublicItem {
  id: string;
  teil: 1 | 2 | 3;
  prompt: string;
  options: Record<"a" | "b" | "c", string>;
}

export interface LesenAdPublic {
  label: "a" | "b" | "c" | "d" | "e" | "f";
  title: string;
  body: string;
}

export interface LesenMatchPublicItem {
  id: string;
  teil: 4;
  person_name: string;
  situation: string;
}

export type LesenPublicTeil =
  | {
    teil: 1 | 2 | 3;
    title: string;
    text_type: string;
    body: string;
    items: LesenChoicePublicItem[];
  }
  | {
    teil: 4;
    title: string;
    ads: LesenAdPublic[];
    items: LesenMatchPublicItem[];
  };

export interface LesenPublicPayload {
  module: "lesen";
  set_id: string;
  teile: LesenPublicTeil[];
}

export interface HoerenIconOption {
  icon: string;
  label: string;
}

export interface HoerenTeil1PublicItem {
  id: string;
  teil: 1;
  plays: 2;
  prompt: string;
  options: Record<"a" | "b" | "c", string>;
}

export interface HoerenTeil2PublicItem {
  id: string;
  teil: 2;
  prompt: string;
}

export interface HoerenTeil3PublicItem {
  id: string;
  teil: 3;
  plays: 1;
  prompt: string;
  options: Record<"a" | "b" | "c", HoerenIconOption>;
}

export interface HoerenTeil4PublicItem {
  id: string;
  teil: 4;
  statement: string;
}

export type HoerenPublicTeil =
  | { teil: 1; items: HoerenTeil1PublicItem[] }
  | {
    teil: 2;
    plays: 1;
    title: string;
    options: Record<
      "a" | "b" | "c" | "d" | "e" | "f" | "g" | "h" | "i",
      HoerenIconOption
    >;
    items: HoerenTeil2PublicItem[];
  }
  | { teil: 3; items: HoerenTeil3PublicItem[] }
  | {
    teil: 4;
    plays: 2;
    title: string;
    items: HoerenTeil4PublicItem[];
  };

export interface HoerenPublicPayload {
  module: "hoeren";
  set_id: string;
  teile: HoerenPublicTeil[];
}

export interface HoerenMeta {
  max_plays_by_clip: Record<string, number | null>;
  play_counts: Record<string, number>;
  pause_before_repeat_ms: number;
}

export interface SchreibenPublicTask {
  id: string;
  set_id: string;
  teil: 1 | 2;
  task_type: "sms" | "email";
  register: "du" | "Sie";
  word_min: number;
  word_max: number;
  situation: string;
  content_points: [string, string, string];
}

export interface SchreibenPublicPayload {
  module: "schreiben";
  set_id: string;
  tasks: SchreibenPublicTask[];
}

export interface SchreibenDeterministicChecks {
  word_count: number;
  word_min: number;
  word_max: number;
  word_status: string;
  under_50_percent: boolean;
  has_greeting: boolean;
  has_closing: boolean;
  expected_register: string;
  detected_register: string;
  register_ok: boolean;
  register_note: string;
}

export interface SchreibenCriterion {
  grade: "A" | "B" | "C" | "D" | "E";
  score: number;
  reason: string;
}

export interface SchreibenCorrection {
  original: string;
  correction: string;
  explanation_de: string;
  explanation_en: string;
}

export interface SchreibenTaskEvaluation {
  task_id: string;
  teil: 1 | 2;
  raw_score: number;
  max_raw: number;
  deterministic: SchreibenDeterministicChecks;
  grade_e_zeroed: boolean;
  content_points: { point: string; covered: boolean; quote: string }[];
  criteria: Record<
    "task_fulfilment" | "coherence" | "vocabulary" | "structures",
    SchreibenCriterion
  >;
  corrections: SchreibenCorrection[];
  generated_by_model: string;
}

export interface AttemptResultItem {
  item_id: string;
  teil: number;
  user_answer: string;
  correct_answer: string;
  correct: boolean;
  rationale: string;
  flag: string | null;
}

export interface AttemptSubmitResult {
  attempt_id: string;
  module: string;
  set_id: string;
  mode: AttemptMode;
  raw_score: number;
  max_raw: number;
  scaled_score: number;
  max_scaled: number;
  disclaimer: string;
  feedback_hidden: boolean;
  items: AttemptResultItem[];
  tasks?: SchreibenTaskEvaluation[];
}

export interface AttemptStateResponse {
  attempt_id: string;
  module: ModuleName;
  set_id: string;
  mode: AttemptMode;
  status: string;
  started_at: string;
  finished_at?: string | null;
  timer_minutes: number | null;
  remaining_seconds?: number | null;
  answers: Record<string, string>;
  payload: LesenPublicPayload | HoerenPublicPayload | SchreibenPublicPayload;
  hoeren_meta?: HoerenMeta;
  evaluations?: Record<string, SchreibenTaskEvaluation>;
  result?: AttemptSubmitResult;
}

export type MockStage =
  | "lesen"
  | "break_hoeren"
  | "hoeren"
  | "break_schreiben"
  | "schreiben"
  | "break_sprechen"
  | "sprechen"
  | "completed";

export interface MockWrittenModuleScore {
  set_id: string;
  raw_score: number;
  max_raw: number;
  scaled_score: number;
  max_scaled: number;
}

export interface MockSprechenModuleScore {
  session_id: string | null;
  scaled_score: number;
  max_scaled: number;
  formula: string;
  task_fulfilment_score: number;
  language_score: number;
  note: string;
  report?: ExamReportData;
}

export interface MockExamResult {
  written_total: number;
  written_max: number;
  oral_total: number;
  oral_max: number;
  total_score: number;
  total_max: number;
  pass_rules: {
    pass_total: number;
    pass_written_min: number;
    pass_oral_min: number;
  };
  passed: boolean;
  disclaimer: string;
  modules: {
    lesen: MockWrittenModuleScore;
    hoeren: MockWrittenModuleScore;
    schreiben: MockWrittenModuleScore;
    sprechen: MockSprechenModuleScore;
  };
}

export interface MockExamState {
  mock_id: string;
  stage: MockStage;
  started_at: string;
  finished_at: string | null;
  module_statuses: {
    lesen: string;
    hoeren: string;
    schreiben: string;
    sprechen: string;
  };
  active_attempt: AttemptStateResponse | null;
  result: MockExamResult | null;
}

export interface ProgressSkillEntry {
  attempt_id?: string;
  session_id?: string;
  set_id?: string;
  mode?: string;
  date: string;
  raw_score?: number | null;
  scaled_score: number | null;
  max_scaled: number;
  task_fulfilment?: number;
  language?: number;
  formula?: string;
}

export interface ProgressDashboardData {
  skills: {
    lesen: ProgressSkillEntry[];
    hoeren: ProgressSkillEntry[];
    schreiben: ProgressSkillEntry[];
    sprechen: ProgressSkillEntry[];
  };
  simulations?: {
    completed_count: number;
    recent: {
      session_id: string;
      scenario_id: string | null;
      date: string;
    }[];
  };
  recent_mocks: {
    mock_id: string;
    started_at: string;
    finished_at: string | null;
    total_score: number | null;
    passed: boolean | null;
    breakdown: MockExamResult | null;
  }[];
  streak: {
    active_days_last_7: number;
    current_streak_days: number;
    last_practice_date: string | null;
  };
  mistakes: {
    total_unreviewed: number;
    by_module: Record<string, number>;
    items: {
      id: number;
      module: string;
      item_id: string;
      user_answer: string;
      correct_answer: string;
      rationale: string;
      created_at: string;
    }[];
  };
  sprechen_formula: string;
}

export interface MistakeRetryItem {
  mistake_id: number;
  kind: "choice" | "review";
  module: string;
  item_id: string;
  teil?: number;
  prompt: string;
  context: string;
  options?: Record<string, string>;
  previous_answer: string;
  sample_or_correction?: string;
  rationale?: string;
}

export interface MistakeRetrySubmitResult {
  graded_count: number;
  correct_count: number;
  results: {
    mistake_id: number;
    item_id: string;
    module: string;
    user_answer: string;
    correct_answer: string;
    correct: boolean;
    rationale: string;
  }[];
}

export interface CatalogLevel {
  code: string;
  name: string;
  profile_id: string;
  available: boolean;
}

export interface CatalogExam {
  code: string;
  name: string;
  levels: CatalogLevel[];
}

export interface CatalogLanguage {
  code: string;
  name: string;
  native_name?: string | null;
  exams: CatalogExam[];
}

export interface CatalogFile {
  default_profile_id: string;
  languages: CatalogLanguage[];
}

export interface ProfileModuleSpec {
  id?: string;
  enabled: boolean;
  label: string;
  display_name?: string;
  native_term?: string | null;
  type?: "reading" | "listening" | "writing" | "speaking" | null;
  description?: string;
  allowed_modes?: string[];
  parts: number;
  expected_items: number;
  timer_minutes: number;
  max_raw: number;
  max_scaled: number;
}

export interface MockExamStructure {
  module_order: string[];
  break_minutes: number;
  estimated_minutes: number;
}

export interface PublicExamProfile {
  id: string;
  available: boolean;
  language_code: string;
  language_name: string;
  exam_code: string;
  exam_name: string;
  level_code: string;
  level_name: string;
  provider_name?: string;
  display_name: string;
  suite_title: string;
  short_label: string;
  non_affiliation_notice: string;
  disclaimer_text?: string;
  locale: {
    speech_recognition_lang: string;
    tts_voice_lang: string;
  };
  scoring: {
    scale_factor: number;
    pass_total: number;
    pass_written_min: number;
    pass_oral_min: number;
    written_max: number;
    oral_max: number;
    total_max: number;
    module_max_scaled: number;
    sprechen_score_formula: string;
    rubric_reference?: string;
  };
  mock_exam?: MockExamStructure;
  modules: Record<string, ProfileModuleSpec>;
}

export interface UserExamEnrollment {
  profile_id: string;
  enrolled_at: string;
  is_active: boolean;
}

export interface UserExamsResponse {
  active_profile_id: string;
  exams: UserExamEnrollment[];
}

export interface CatalogResponse {
  default_profile_id: string;
  catalog: CatalogFile;
  profiles: Record<string, PublicExamProfile>;
}

export type SimCategory =
  | "Housing"
  | "University"
  | "Daily life"
  | "Health"
  | "Travel"
  | "Work";

export interface SimulationGoalBrief {
  id: string;
  label: string;
}

export interface SimulationGoalState extends SimulationGoalBrief {
  achieved: boolean;
  evidence: string;
}

export interface SimulationScenario {
  id: string;
  title: string;
  category: SimCategory;
  setting: string;
  persona_role: string;
  register: "du" | "Sie";
  learner_role: string;
  goals: SimulationGoalBrief[];
  max_learner_turns: number;
  hint_phrases: string[];
  hints_enabled: boolean;
  estimated_minutes: number;
  difficulty: "A2" | "A2+" | "B1";
  status: string;
  approved_at?: string | null;
  approved_by?: string | null;
}

export interface SimulationReportData {
  kind: "simulation";
  scenario_id: string;
  scenario_title: string;
  disclaimer: string;
  goals: SimulationGoalState[];
  mistakes: MistakeItem[];
  useful_phrases: string[];
  summary: string;
  pronunciation: PronunciationDisplay;
  talk_share: TalkShareSummary;
  generated_by_model: string;
}

export function isSimulationReport(
  report: ExamReportData | SimulationReportData | null | undefined,
): report is SimulationReportData {
  return Boolean(report && "kind" in report && report.kind === "simulation");
}

export type SimulationServerMessage =
  | {
    type: "state";
    phase: "READY" | "ACTIVE" | "FINISHED";
    learner_turns: number;
    max_turns: number;
    goals: SimulationGoalState[];
    talk_share?: TalkShareSummary;
    voice_info?: SessionVoiceInfo;
  }
  | { type: "user_final"; text: string }
  | {
    type: "bot";
    role: "partner";
    text: string;
    speak: boolean;
    audio_url?: string | null;
  }
  | { type: "sim_report"; session_id: string | null; data: SimulationReportData }
  | { type: "error"; code: string; message: string };

export class SimulationSocket {
  private ws: WebSocket | null = null;
  private disposed = false;

  connect(
    scenarioId: string,
    handlers: {
      onOpen?: () => void;
      onMessage: (message: SimulationServerMessage) => void;
      onClose?: (event: CloseEvent) => void;
      onError?: () => void;
    },
    options?: { profileId?: string | null },
  ): void {
    this.disposed = false;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const params = new URLSearchParams();
    if (options?.profileId) {
      params.set("profile", options.profileId);
    }
    const qs = params.toString();
    const url = `${protocol}//${window.location.host}/ws/simulation/${encodeURIComponent(scenarioId)}${qs ? `?${qs}` : ""}`;
    const socket = new WebSocket(url);
    this.ws = socket;

    socket.onopen = () => {
      if (this.disposed || this.ws !== socket) {
        socket.close(1000, "client closed");
        return;
      }
      handlers.onOpen?.();
    };
    socket.onmessage = (event) => {
      if (this.disposed || this.ws !== socket || typeof event.data !== "string") {
        return;
      }
      try {
        const parsed = JSON.parse(event.data) as SimulationServerMessage;
        handlers.onMessage(parsed);
      } catch {
        handlers.onMessage({
          type: "error",
          code: "parse_error",
          message: "Received an unreadable response from the server.",
        });
      }
    };
    socket.onerror = () => {
      if (this.disposed || this.ws !== socket) {
        return;
      }
      handlers.onError?.();
    };
    socket.onclose = (event) => {
      if (this.disposed || this.ws !== socket) {
        return;
      }
      handlers.onClose?.(event);
    };
  }

  sendStart(): void {
    this.sendJson({ type: "start" });
  }

  sendUserText(text: string): void {
    this.sendJson({ type: "user_text", text });
  }

  sendAudio(wavBuffer: ArrayBuffer): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(wavBuffer);
    }
  }

  sendInterim(text: string): void {
    this.sendJson({ type: "interim", text });
  }

  sendRepeat(): void {
    this.sendJson({ type: "repeat" });
  }

  sendEnd(): void {
    this.sendJson({ type: "end" });
  }

  close(): void {
    this.disposed = true;
    const socket = this.ws;
    this.ws = null;
    if (!socket) {
      return;
    }
    socket.onmessage = null;
    socket.onerror = null;
    socket.onclose = null;
    if (socket.readyState === WebSocket.OPEN) {
      socket.onopen = null;
      socket.close(1000, "client closed");
    } else if (socket.readyState === WebSocket.CONNECTING) {
      socket.onopen = () => {
        socket.onopen = null;
        socket.close(1000, "client closed");
      };
    }
  }

  private sendJson(payload: Record<string, unknown>): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }
}
