"""Browser speechSynthesis text-to-speech provider."""

from app.providers.base import TTSResult


class BrowserTTSProvider:
    """Default TTS provider: instructs the browser to speak bot text locally."""

    async def synthesize(self, text: str, *, role: str = "partner") -> TTSResult:
        """Return no server audio bytes; frontend speaks via speechSynthesis."""
        return TTSResult(audio_bytes=None, mime_type=None, speak_in_browser=True)
