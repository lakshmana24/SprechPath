"""Stub local Piper text-to-speech provider for future self-hosting."""

from app.providers.base import TTSResult


class PiperTTSProvider:
    """Placeholder TTS provider for local Piper synthesis on the personal laptop."""

    async def synthesize(self, text: str, *, role: str = "partner") -> TTSResult:
        """Raise NotImplementedError until Piper is installed in a later phase."""
        raise NotImplementedError(
            "Local Piper TTS is not installed in this phase; set TTS_PROVIDER=browser."
        )
