"""Deterministic fake providers for offline/E2E testing when FAKE_PROVIDERS=true."""

import hashlib
import json
import math
from pathlib import Path
import struct
import wave

from app.audio_cache import enforce_cache_limit, resolve_cached_audio_path
from app.config import Settings, resolve_repo_path
from app.providers.base import ChatMessage, LLMResponse, SafetyResult, TTSResult
from app.providers.tts_piper import PiperTTSProvider
from app.voices import VoiceSpec


def _write_tone_wav(out_path: Path, *, duration_ms: int = 180, freq_hz: int = 330) -> int:
    """Write a small 16 kHz mono 16-bit PCM WAV clip to disk."""
    rate = 16000
    n_frames = max(160, round(rate * duration_ms / 1000.0))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    frames = bytearray()
    for i in range(n_frames):
        # Soft gentle fade-in/out tone so browsers treat audio as valid playable media.
        env = min(1.0, i / 160.0, (n_frames - i) / 160.0)
        sample = int(900 * env * math.sin(2.0 * math.pi * freq_hz * i / rate))
        frames.extend(struct.pack("<h", sample))

    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(bytes(frames))
    return duration_ms


class FakeSTTProvider:
    """Deterministic STT returning realistic Goethe A2 German text."""

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        _ = (audio_bytes, language, filename)
        return "Guten Tag! Ich heiße Anna, komme aus München und lerne Deutsch."


class FakeLLMProvider:
    """Deterministic LLM returning A2 dialogue lines, Schreiben evaluations, or ExamReport JSON."""

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        _ = (max_tokens, temperature, raise_on_failure)
        combined = "\n".join(m.content for m in messages)

        if json_mode and "useful_phrases" in combined:
            payload = {
                "goals": [
                    {
                        "id": "g1",
                        "label": "Greet and state your request",
                        "achieved": True,
                        "evidence": "Guten Tag! Ich möchte gern...",
                    }
                ],
                "mistakes": [
                    {
                        "mistake": "ich möchte ein Tisch",
                        "correction": "ich möchte einen Tisch",
                        "note": "Akkusativ maskulin: einen Tisch.",
                    }
                ],
                "useful_phrases": [
                    "Guten Tag, ich hätte gern ...",
                    "Können Sie das bitte wiederholen?",
                    "Was kostet das zusammen?",
                    "Haben Sie noch einen Termin frei?",
                    "Vielen Dank für Ihre Hilfe!",
                ],
                "summary": (
                    "You kept the conversation clear and polite at A2 level. "
                    "Practise the useful phrases below for even more confidence."
                ),
            }
            return LLMResponse(
                text=json.dumps(payload, ensure_ascii=False),
                model="fake/a2-llm",
                total_tokens=110,
            )

        if json_mode and "phrases_to_practise" in combined:
            payload = {
                "task_fulfilment": {
                    "score": 4,
                    "reason": "Aufgaben gut erfüllt und passende Fragen gestellt.",
                    "examples": ["Ich heiße Anna und komme aus München."],
                },
                "language": {
                    "score": 4,
                    "reason": "Verständliches A2-Deutsch mit einfachen Nebensätzen.",
                    "examples": ["Ich habe am Freitag Zeit."],
                },
                "mistakes": [
                    {
                        "mistake": "am Freitag ich habe Zeit",
                        "correction": "am Freitag habe ich Zeit",
                        "note": "Das Verb steht an Position zwei.",
                    }
                ],
                "phrases_to_practise": [
                    "Wie geht es Ihnen?",
                    "Wann haben Sie Zeit?",
                    "Ich komme aus Deutschland.",
                    "Das ist eine gute Idee.",
                    "Treffen wir uns um vier Uhr?",
                ],
            }
            return LLMResponse(
                text=json.dumps(payload, ensure_ascii=False),
                model="fake/a2-llm",
                total_tokens=140,
            )

        if json_mode:
            payload = {
                "content_points": [
                    {"point": "Punkt 1", "covered": True, "quote": "Hallo"},
                    {"point": "Punkt 2", "covered": True, "quote": "Zeit"},
                    {"point": "Punkt 3", "covered": True, "quote": "Freitag"},
                ],
                "criteria": {
                    "task_fulfilment": {
                        "grade": "A",
                        "score": 2.5,
                        "reason": "Alle drei Inhaltspunkte sind klar behandelt.",
                    },
                    "coherence": {
                        "grade": "A",
                        "score": 2.5,
                        "reason": "Logischer Aufbau mit Anrede und Grußformel.",
                    },
                    "vocabulary": {
                        "grade": "B",
                        "score": 2.0,
                        "reason": "Passender A2-Wortschatz für den Alltag.",
                    },
                    "structures": {
                        "grade": "A",
                        "score": 2.5,
                        "reason": "Kurze, korrekte Hauptsätze und Nebensätze.",
                    },
                },
                "corrections": [
                    {
                        "original": "am Freitag ich kann",
                        "correction": "am Freitag kann ich",
                        "explanation_de": "Nach einer Zeitangabe steht das Verb an Position 2.",
                        "explanation_en": "After a time expression, the verb moves to position 2.",
                    }
                ],
            }
            return LLMResponse(
                text=json.dumps(payload, ensure_ascii=False),
                model="fake/a2-llm",
                total_tokens=120,
            )

        if "Alltagssituation:" in combined:
            reply = "Gern! Wie kann ich Ihnen heute genau helfen?"
        elif "Examiner" in combined or "Prüfer" in combined:
            reply = "Danke schön. Bitte machen Sie jetzt weiter."
        else:
            reply = "Das klingt gut! Ich habe am Freitag Zeit."

        return LLMResponse(text=reply, model="fake/a2-llm", total_tokens=18)


class FakeSafetyProvider:
    """Deterministic safety guard honoring jailbreak markers."""

    async def check(self, text: str) -> SafetyResult:
        unsafe = "jailbreak" in text.lower()
        return SafetyResult(
            safe=not unsafe,
            raw_label="JAILBREAK" if unsafe else "BENIGN",
        )


class FakeTTSProvider(PiperTTSProvider):
    """Deterministic Piper-compatible TTS generating cached WAV clips without a binary."""

    def __init__(self, settings: Settings) -> None:
        fake_root = resolve_repo_path(settings.voices_dir)
        synthetic_pool = [
            VoiceSpec(
                id="de_DE-fake-female",
                display_name="Eva (Fake Piper Female)",
                gender="female",
                enabled=True,
                model_path=fake_root / "de_DE-fake-female.onnx",
                config_path=fake_root / "de_DE-fake-female.onnx.json",
                base_length_scale=1.0,
                config_length_scale=1.0,
            ),
            VoiceSpec(
                id="de_DE-fake-male",
                display_name="Lukas (Fake Piper Male)",
                gender="male",
                enabled=True,
                model_path=fake_root / "de_DE-fake-male.onnx",
                config_path=fake_root / "de_DE-fake-male.onnx.json",
                base_length_scale=1.0,
                config_length_scale=1.0,
            ),
            VoiceSpec(
                id="de_DE-fake-neutral",
                display_name="Alex (Fake Piper Neutral)",
                gender="unknown",
                enabled=True,
                model_path=fake_root / "de_DE-fake-neutral.onnx",
                config_path=fake_root / "de_DE-fake-neutral.onnx.json",
                base_length_scale=1.0,
                config_length_scale=1.0,
            ),
        ]
        super().__init__(settings, voice_pool=synthetic_pool, python_executable="")
        self._available = True
        self._unavailable_reason = None
        self._piper_version = "fake-piper-1.0"

    async def start(self) -> bool:
        self._available = True
        self._unavailable_reason = None
        return True

    async def close(self) -> None:
        return None

    async def preload_voices(self, voice_ids: list[str]) -> None:
        _ = voice_ids
        return None

    async def synthesize(
        self,
        text: str,
        *,
        role: str = "examiner",
        voice_id: str | None = None,
        context_length_scale: float | None = None,
    ) -> TTSResult:
        _ = (role, context_length_scale)
        chosen = voice_id or "de_DE-fake-female"
        digest = hashlib.sha256(f"fake|{chosen}|{text}".encode("utf-8")).hexdigest()
        filename = f"{digest}.wav"
        cached = resolve_cached_audio_path(self.cache_dir, filename)
        if cached is None:
            out_path = (self.cache_dir / filename).resolve()
            _write_tone_wav(out_path, duration_ms=160, freq_hz=330)
            enforce_cache_limit(
                self.cache_dir,
                max_mb=self.settings.audio_cache_max_mb,
                preserve_path=out_path,
            )
        return TTSResult(
            audio_bytes=None,
            mime_type="audio/wav",
            speak_in_browser=False,
            audio_filename=filename,
            duration_ms=160,
        )

    async def synthesize_to_path(
        self,
        *,
        text: str,
        voice_id: str,
        output_path: Path,
        context_length_scale: float | None = None,
    ) -> int:
        _ = (text, voice_id, context_length_scale)
        return _write_tone_wav(output_path, duration_ms=180, freq_hz=360)
