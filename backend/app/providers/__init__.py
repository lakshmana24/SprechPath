"""Provider factory functions configured from Settings."""

from app.config import Settings
from app.providers.base import LLMProvider, SafetyProvider, STTProvider, TTSProvider
from app.providers.fakes import (
    FakeLLMProvider,
    FakeSafetyProvider,
    FakeSTTProvider,
    FakeTTSProvider,
)
from app.providers.groq_llm import GroqLLMRouter, GroqPromptGuard
from app.providers.groq_stt import GroqSTTProvider
from app.providers.stt_local import LocalSTTProvider
from app.providers.tts_browser import BrowserTTSProvider
from app.providers.tts_piper import PiperTTSProvider


def _assert_fake_providers_allowed(settings: Settings) -> None:
    if settings.fake_providers and settings.app_env.strip().lower() == "prod":
        raise RuntimeError(
            "FAKE_PROVIDERS=true is forbidden when APP_ENV=prod."
        )


def create_stt_provider(settings: Settings) -> STTProvider:
    """Instantiate the configured speech-to-text provider."""
    _assert_fake_providers_allowed(settings)
    if settings.fake_providers:
        return FakeSTTProvider()
    provider = settings.stt_provider.strip().lower()
    if provider == "groq":
        return GroqSTTProvider(settings)
    if provider == "local":
        return LocalSTTProvider()
    raise ValueError(f"Unsupported STT_PROVIDER: {settings.stt_provider}")


def create_llm_provider(settings: Settings) -> LLMProvider:
    """Instantiate the configured LLM router."""
    _assert_fake_providers_allowed(settings)
    if settings.fake_providers:
        return FakeLLMProvider()
    return GroqLLMRouter(settings)


def create_tts_provider(settings: Settings) -> TTSProvider:
    """Instantiate the configured text-to-speech provider."""
    _assert_fake_providers_allowed(settings)
    if settings.fake_providers:
        return FakeTTSProvider(settings)
    provider = settings.tts_provider.strip().lower()
    if provider == "browser":
        return BrowserTTSProvider()
    if provider == "piper":
        return PiperTTSProvider(settings)
    raise ValueError(f"Unsupported TTS_PROVIDER: {settings.tts_provider}")


def create_safety_provider(settings: Settings) -> SafetyProvider:
    """Instantiate the optional input safety provider."""
    _assert_fake_providers_allowed(settings)
    if settings.fake_providers:
        return FakeSafetyProvider()
    return GroqPromptGuard(settings)
