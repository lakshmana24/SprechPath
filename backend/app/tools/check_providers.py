"""CLI smoke check for Groq LLM models and Groq Whisper STT.

Usage (from backend/):
    python -m app.tools.check_providers
"""

import asyncio
import io
import math
import struct
import sys
import time
import wave

from app.config import Settings, get_settings
from app.providers.base import ChatMessage, ProviderError
from app.providers.groq_llm import GroqLLMRouter
from app.providers.groq_stt import GroqSTTProvider


def build_test_wav(duration_seconds: float = 0.5, sample_rate: int = 16000) -> bytes:
    """Generate a short 16 kHz mono 16-bit PCM WAV tone in memory."""
    num_frames = int(duration_seconds * sample_rate)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        frames = bytearray()
        for idx in range(num_frames):
            sample = int(4000 * math.sin(2 * math.pi * 440.0 * idx / sample_rate))
            frames.extend(struct.pack("<h", sample))
        wav_file.writeframes(bytes(frames))
    return buffer.getvalue()


async def run_checks(settings: Settings) -> int:
    """Ping each configured LLM model and Groq STT, printing latencies."""
    if not settings.groq_api_key.strip():
        sys.stderr.write("ERROR: GROQ_API_KEY is empty in .env; set it before running.\n")
        return 1

    router = GroqLLMRouter(settings)
    stt = GroqSTTProvider(settings)
    test_messages = [
        ChatMessage(
            role="user",
            content="Hallo! Ich heiße Anna. Antworte bitte in einem kurzen Satz auf Deutsch.",
        )
    ]

    failures = 0
    sys.stdout.write(f"Checking {len(settings.llm_models)} LLM model(s)...\n")
    for model in settings.llm_models:
        start = time.perf_counter()
        try:
            reply = await router.generate(
                test_messages,
                model_override=model,
                raise_on_failure=True,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            sys.stdout.write(
                f"  [OK] {model} | {elapsed_ms:.0f} ms | {reply.total_tokens} tokens | {reply.text}\n"
            )
        except ProviderError as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            failures += 1
            sys.stdout.write(f"  [FAIL] {model} | {elapsed_ms:.0f} ms | {exc}\n")

    sys.stdout.write(f"\nChecking STT model ({settings.stt_model})...\n")
    wav_bytes = build_test_wav()
    start = time.perf_counter()
    try:
        transcript = await stt.transcribe(wav_bytes, language=settings.stt_language)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        display = transcript if transcript else "<empty transcript on tone>"
        sys.stdout.write(
            f"  [OK] {settings.stt_model} | {elapsed_ms:.0f} ms | {display}\n"
        )
    except ProviderError as exc:
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        failures += 1
        sys.stdout.write(f"  [FAIL] {settings.stt_model} | {elapsed_ms:.0f} ms | {exc}\n")

    return 0 if failures == 0 else 1


def main() -> None:
    """Entrypoint for python -m app.tools.check_providers."""
    settings = get_settings()
    exit_code = asyncio.run(run_checks(settings))
    raise SystemExit(exit_code)


if __name__ == "__main__":
    main()
