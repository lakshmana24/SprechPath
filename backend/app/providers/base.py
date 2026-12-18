"""Provider protocols, shared data models, and error types."""

from dataclasses import dataclass
from typing import Literal, Protocol


class ProviderError(Exception):
    """Raised when an upstream AI provider call fails."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retry_after = retry_after


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """Single message in an LLM chat completion request."""

    role: Literal["system", "user", "assistant"]
    content: str


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Normalized reply from an LLM provider or router fallback."""

    text: str
    model: str
    total_tokens: int
    is_fallback: bool = False


@dataclass(frozen=True, slots=True)
class TTSResult:
    """Speech synthesis output; browser TTS returns no server audio bytes."""

    audio_bytes: bytes | None
    mime_type: str | None
    speak_in_browser: bool
    audio_filename: str | None = None
    duration_ms: int | None = None
    fallback_reason: str | None = None


@dataclass(frozen=True, slots=True)
class SafetyResult:
    """Input safety check decision."""

    safe: bool
    raw_label: str


class STTProvider(Protocol):
    """Speech-to-text transcription interface."""

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        """Transcribe WAV audio bytes into text."""


class LLMProvider(Protocol):
    """Dialogue / report generation interface."""

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        """Generate a completion for the given conversation messages."""


class TTSProvider(Protocol):
    """Text-to-speech synthesis interface."""

    async def synthesize(self, text: str, *, role: str = "partner") -> TTSResult:
        """Synthesize speech or instruct the browser to speak the text."""


class SafetyProvider(Protocol):
    """Optional prompt-injection / input safety check interface."""

    async def check(self, text: str) -> SafetyResult:
        """Return whether user text is safe to forward to the dialogue model."""
