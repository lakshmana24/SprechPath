"""Provider factory functions configured from Settings."""

from app.config import Settings
from app.providers.base import LLMProvider, SafetyProvider, STTProvider, TTSProvider
from app.providers.groq_llm import GroqLLMRouter, GroqPromptGuard
from app.providers.groq_stt import GroqSTTProvider
from app.providers.stt_local import LocalSTTProvider
from app.providers.tts_browser import BrowserTTSProvider
from app.providers.tts_piper import PiperTTSProvider


def create_stt_provider(settings: Settings) -> STTProvider:
    """Instantiate the configured speech-to-text provider."""
    provider = settings.stt_provider.strip().lower()
    if provider == "groq":
        return GroqSTTProvider(settings)
    if provider == "local":
        return LocalSTTProvider()
    raise ValueError(f"Unsupported STT_PROVIDER: {settings.stt_provider}")


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLM router."""
    return GroqLLMRouter(settings)


def create_tts_provider(settings: Settings) -> TTSProvider:
    """Instantiate the configured text-to-speech provider."""
    provider = settings.tts_provider.strip().lower()
    if provider == "browser":
        return BrowserTTSProvider()
    if provider == "piper":
        return PiperTTSProvider(settings)
    raise ValueError(f"Unsupported TTS_PROVIDER: {settings.tts_provider}")


def create_safety_provider(settings: Settings) -> SafetyProvider:
    """Instantiate the optional input safety provider."""
    return GroqPromptGuard(settings)
