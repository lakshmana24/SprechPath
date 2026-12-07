import { MicVAD } from "@ricky0123/vad-web";

const DEFAULT_SAMPLE_RATE = 16000;
const DEFAULT_REDEMPTION_MS = Number(
  import.meta.env.VITE_VAD_REDEMPTION_MS || 3000,
);

/**
 * Encode mono Float32 PCM samples (in [-1, 1]) as a 16-bit PCM RIFF/WAVE buffer.
 */
export function encodeWav(
  samples: Float32Array,
  sampleRate: number = DEFAULT_SAMPLE_RATE,
): ArrayBuffer {
  const numSamples = samples.length;
  const dataBytes = numSamples * 2;
  const buffer = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buffer);

  writeAscii(view, 0, "RIFF");
  view.setUint32(4, 36 + dataBytes, true);
  writeAscii(view, 8, "WAVE");
  writeAscii(view, 12, "fmt ");
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // Audio format = PCM
  view.setUint16(22, 1, true); // Channels = mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true); // Byte rate = sampleRate * 1 * 2
  view.setUint16(32, 2, true); // Block align
  view.setUint16(34, 16, true); // Bits per sample
  writeAscii(view, 36, "data");
  view.setUint32(40, dataBytes, true);

  let offset = 44;
  for (let i = 0; i < numSamples; i++) {
    const raw = samples[i] ?? 0;
    const clamped = Math.max(-1, Math.min(1, raw));
    const int16 =
      clamped < 0 ? Math.round(clamped * 0x8000) : Math.round(clamped * 0x7fff);
    view.setInt16(offset, int16, true);
    offset += 2;
  }

  return buffer;
}

function writeAscii(view: DataView, offset: number, text: string): void {
  for (let i = 0; i < text.length; i++) {
    view.setUint8(offset + i, text.charCodeAt(i));
  }
}

export function isMicrophoneSupported(): boolean {
  return (
    typeof navigator !== "undefined" &&
    Boolean(navigator.mediaDevices?.getUserMedia) &&
    typeof window !== "undefined" &&
    typeof window.AudioContext !== "undefined"
  );
}

export function classifyMicError(error: unknown): string {
  if (!isMicrophoneSupported()) {
    return "Microphone capture is not supported in this browser. You can still use text input below.";
  }
  const name = error instanceof Error ? error.name : "";
  if (name === "NotAllowedError" || name === "PermissionDeniedError") {
    return "Microphone permission was denied. Allow microphone access in your browser settings or use text input below.";
  }
  if (name === "NotFoundError" || name === "DevicesNotFoundError") {
    return "No microphone was found on this device. Connect a mic or use text input below.";
  }
  if (name === "NotReadableError" || name === "TrackStartError") {
    return "Your microphone is busy in another application.";
  }
  return error instanceof Error
    ? `Could not start microphone (${error.message}).`
    : "Could not start microphone.";
}

export interface VoiceCaptureCallbacks {
  onSpeechStart: () => void;
  onSpeechEnd: (wavBuffer: ArrayBuffer) => void;
  onVADMisfire?: () => void;
}

export class VoiceCapture {
  private vad: MicVAD | null = null;
  private paused = true;
  private destroyed = false;

  async start(callbacks: VoiceCaptureCallbacks): Promise<void> {
    if (!isMicrophoneSupported()) {
      throw new Error("Microphone capture is not supported in this browser.");
    }

    const vad = await MicVAD.new({
      baseAssetPath: "/vad/",
      onnxWASMBasePath: "/vad/",
      model: "v5",
      startOnLoad: false,
      preSpeechPadMs: 320,
      redemptionMs: Number.isFinite(DEFAULT_REDEMPTION_MS)
        ? DEFAULT_REDEMPTION_MS
        : 3000,
      minSpeechMs: 250,
      positiveSpeechThreshold: 0.45,
      negativeSpeechThreshold: 0.30,
      onSpeechStart: () => {
        if (!this.paused && !this.destroyed) {
          callbacks.onSpeechStart();
        }
      },
      onSpeechEnd: (audio) => {
        if (this.paused || this.destroyed) {
          return;
        }
        const wav = encodeWav(audio, DEFAULT_SAMPLE_RATE);
        callbacks.onSpeechEnd(wav);
      },
      onVADMisfire: () => {
        if (!this.paused && !this.destroyed) {
          callbacks.onVADMisfire?.();
        }
      },
    });

    if (this.destroyed) {
      await vad.destroy();
      return;
    }

    this.vad = vad;
    this.paused = false;
    await vad.start();
  }

  async pause(): Promise<void> {
    this.paused = true;
    if (this.vad) {
      await this.vad.pause();
    }
  }

  async resume(): Promise<void> {
    this.paused = false;
    if (this.vad && !this.destroyed) {
      await this.vad.start();
    }
  }

  async destroy(): Promise<void> {
    this.destroyed = true;
    this.paused = true;
    const current = this.vad;
    this.vad = null;
    if (current) {
      await current.destroy();
    }
  }
}
