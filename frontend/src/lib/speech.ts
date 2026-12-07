interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionResultListLike {
  length: number;
  [index: number]: SpeechRecognitionResultLike;
}

interface SpeechRecognitionEventLike extends Event {
  resultIndex: number;
  results: SpeechRecognitionResultListLike;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: ((event: Event) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}

type SpeechRecognitionConstructor = new () => SpeechRecognitionInstance;

function getSpeechRecognitionCtor(): SpeechRecognitionConstructor | null {
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionConstructor;
    webkitSpeechRecognition?: SpeechRecognitionConstructor;
  };
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null;
}

export function isSpeechRecognitionSupported(): boolean {
  return getSpeechRecognitionCtor() !== null;
}

export function isSpeechSynthesisSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

export class LiveSpeechRecognizer {
  private recognition: SpeechRecognitionInstance | null = null;
  private active = false;
  private paused = false;
  private readonly lang: string;
  private readonly onInterim: (text: string) => void;

  constructor(options: { lang?: string; onInterim: (text: string) => void }) {
    this.lang = options.lang ?? "de-DE";
    this.onInterim = options.onInterim;
  }

  start(): boolean {
    const Ctor = getSpeechRecognitionCtor();
    if (!Ctor) {
      return false;
    }
    this.stop();
    const rec = new Ctor();
    rec.lang = this.lang;
    rec.interimResults = true;
    rec.continuous = true;

    rec.onresult = (event) => {
      if (this.paused || !this.active) {
        return;
      }
      const parts: string[] = [];
      for (let i = 0; i < event.results.length; i++) {
        const result = event.results[i];
        const text = result?.[0]?.transcript?.trim();
        if (text) {
          parts.push(text);
        }
      }
      const combined = parts.join(" ").trim();
      if (combined) {
        this.onInterim(combined);
      }
    };

    rec.onerror = () => {
      // Non-fatal: Groq STT remains the scoring transcript source.
    };

    rec.onend = () => {
      if (this.active && !this.paused && this.recognition === rec) {
        try {
          rec.start();
        } catch {
          // Ignore rapid restart errors if recognition is already transitioning.
        }
      }
    };

    this.recognition = rec;
    this.active = true;
    this.paused = false;
    try {
      rec.start();
      return true;
    } catch {
      return false;
    }
  }

  pause(): void {
    this.paused = true;
    this.onInterim("");
    if (this.recognition) {
      try {
        this.recognition.abort();
      } catch {
        // Ignore if already stopped.
      }
    }
  }

  resume(): void {
    if (!this.active || !this.paused) {
      return;
    }
    this.paused = false;
    if (this.recognition) {
      try {
        this.recognition.start();
      } catch {
        // Ignore if already running.
      }
    }
  }

  stop(): void {
    this.active = false;
    this.paused = false;
    const rec = this.recognition;
    this.recognition = null;
    if (rec) {
      rec.onresult = null;
      rec.onerror = null;
      rec.onend = null;
      try {
        rec.abort();
      } catch {
        // Ignore if already stopped.
      }
    }
  }
}

export interface BotSpeechItem {
  role: "examiner" | "partner";
  text: string;
  onStart?: () => void;
}

export class BotSpeaker {
  private readonly lang: string;
  private voices: SpeechSynthesisVoice[] = [];
  private queue: BotSpeechItem[] = [];
  private speaking = false;
  private watchdogTimer: number | null = null;
  private onDrain: (() => void) | null = null;
  private readonly onVoicesReady?: (hasGerman: boolean) => void;
  private readonly handleVoicesChanged = () => {
    this.refreshVoices();
  };

  constructor(options?: {
    lang?: string;
    onDrain?: () => void;
    onVoicesReady?: (hasGerman: boolean) => void;
  }) {
    this.lang = options?.lang ?? "de-DE";
    this.onDrain = options?.onDrain ?? null;
    this.onVoicesReady = options?.onVoicesReady;

    if (isSpeechSynthesisSupported()) {
      this.refreshVoices();
      window.speechSynthesis.addEventListener(
        "voiceschanged",
        this.handleVoicesChanged,
      );
    }
  }

  refreshVoices(): boolean {
    if (!isSpeechSynthesisSupported()) {
      return false;
    }
    this.voices = window.speechSynthesis.getVoices();
    const german = this.getGermanVoices();
    if (this.voices.length > 0) {
      this.onVoicesReady?.(german.length > 0);
    }
    return german.length > 0;
  }

  enqueue(item: BotSpeechItem): void {
    if (!isSpeechSynthesisSupported() || !item.text.trim()) {
      item.onStart?.();
      this.onDrain?.();
      return;
    }
    this.queue.push(item);
    if (!this.speaking) {
      this.playNext();
    }
  }

  cancel(): void {
    this.queue = [];
    this.clearWatchdog();
    const wasSpeaking = this.speaking;
    this.speaking = false;
    if (isSpeechSynthesisSupported()) {
      window.speechSynthesis.cancel();
    }
    if (wasSpeaking) {
      this.onDrain?.();
    }
  }

  destroy(): void {
    this.cancel();
    this.onDrain = null;
    if (isSpeechSynthesisSupported()) {
      window.speechSynthesis.removeEventListener(
        "voiceschanged",
        this.handleVoicesChanged,
      );
    }
  }

  private getGermanVoices(): SpeechSynthesisVoice[] {
    const targetPrefix = this.lang.split("-")[0]?.toLowerCase() ?? "de";
    const exact = this.voices.filter(
      (v) => v.lang.toLowerCase() === this.lang.toLowerCase(),
    );
    const broad = this.voices.filter((v) =>
      v.lang.toLowerCase().startsWith(targetPrefix),
    );
    return exact.length > 0 ? exact : broad;
  }

  private pickVoice(role: "examiner" | "partner"): SpeechSynthesisVoice | null {
    const german = this.getGermanVoices();
    if (german.length === 0) {
      return null;
    }
    if (role === "examiner") {
      return german[0] ?? null;
    }
    return german[1] ?? german[0] ?? null;
  }

  private playNext(): void {
    const next = this.queue.shift();
    if (!next) {
      this.speaking = false;
      this.clearWatchdog();
      this.onDrain?.();
      return;
    }

    this.speaking = true;
    const utterance = new SpeechSynthesisUtterance(next.text);
    utterance.lang = this.lang;
    const voice = this.pickVoice(next.role);
    if (voice) {
      utterance.voice = voice;
    }
    if (next.role === "examiner") {
      utterance.rate = 0.92;
      utterance.pitch = 0.95;
    } else {
      utterance.rate = 1.0;
      utterance.pitch = 1.08;
    }

    let startedNotified = false;
    let finished = false;
    const finishItem = () => {
      if (finished) {
        return;
      }
      finished = true;
      this.clearWatchdog();
      this.playNext();
    };

    utterance.onstart = () => {
      if (!startedNotified) {
        startedNotified = true;
        next.onStart?.();
      }
    };
    utterance.onend = finishItem;
    utterance.onerror = finishItem;

    // Fallback in case browser speechSynthesis drops onend.
    const watchdogMs = Math.max(5000, next.text.length * 140);
    this.clearWatchdog();
    this.watchdogTimer = window.setTimeout(finishItem, watchdogMs);

    try {
      window.speechSynthesis.speak(utterance);
      if (!startedNotified) {
        startedNotified = true;
        next.onStart?.();
      }
    } catch {
      finishItem();
    }
  }

  private clearWatchdog(): void {
    if (this.watchdogTimer !== null) {
      window.clearTimeout(this.watchdogTimer);
      this.watchdogTimer = null;
    }
  }
}
