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
    display_name: string;
    started_at: string;
    ended_at: string | null;
    status: string;
  };
  report: ExamReportData | null;
  turns: StoredTurnItem[];
}

export type ServerMessage =
  | {
      type: "state";
      part: ExamPart;
      card: ExamCard;
      progress: ExamProgress;
      talk_share?: TalkShareSummary;
    }
  | { type: "user_final"; text: string }
  | {
      type: "bot";
      role: "examiner" | "partner";
      text: string;
      speak: boolean;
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

  connect(handlers: ExamSocketHandlers): void {
    this.disposed = false;
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const url = `${protocol}//${window.location.host}/ws/exam`;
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
