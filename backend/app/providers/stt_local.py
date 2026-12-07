"""Stub local speech-to-text provider for future faster-whisper support."""


class LocalSTTProvider:
    """Placeholder STT provider for local faster-whisper on the personal laptop."""

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        """Raise NotImplementedError until faster-whisper is added in a later phase."""
        raise NotImplementedError(
            "Local faster-whisper STT is not installed in this phase; set STT_PROVIDER=groq."
        )
