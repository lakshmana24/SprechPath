"""Groq Whisper speech-to-text provider using httpx."""

import logging

import httpx

from app.config import Settings
from app.providers.base import ProviderError

logger = logging.getLogger("rumzhi.providers.groq_stt")


class GroqSTTProvider:
    """Speech-to-text provider backed by Groq's OpenAI-compatible transcription API."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        """Transcribe WAV bytes via Groq Whisper and return stripped text."""
        if not audio_bytes:
            raise ProviderError("Cannot transcribe empty audio payload.")
        if not self._settings.groq_api_key.strip():
            raise ProviderError("GROQ_API_KEY is not configured.")

        url = f"{self._settings.groq_base_url.rstrip('/')}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {self._settings.groq_api_key}"}
        data: dict[str, str] = {
            "model": self._settings.stt_model,
            "temperature": str(self._settings.stt_temperature),
            "response_format": "json",
        }
        effective_lang = (
            language
            if language is not None
            else (
                None
                if self._settings.stt_auto_detect_language
                else self._settings.stt_language
            )
        )
        if effective_lang and effective_lang.strip().lower() != "auto":
            data["language"] = effective_lang.strip()
        if self._settings.stt_prompt.strip():
            data["prompt"] = self._settings.stt_prompt.strip()
        files = {"file": (filename, audio_bytes, "audio/wav")}

        try:
            response = await self._post(url, headers=headers, data=data, files=files)
        except httpx.TimeoutException as exc:
            logger.warning("Groq STT request timed out (model=%s)", self._settings.stt_model)
            raise ProviderError("Groq STT request timed out.") from exc
        except httpx.HTTPError as exc:
            logger.warning("Groq STT transport error: %s", type(exc).__name__)
            raise ProviderError(f"Groq STT transport error: {type(exc).__name__}") from exc

        if response.status_code != 200:
            retry_after = _parse_retry_after(response.headers.get("retry-after"))
            logger.warning(
                "Groq STT failed with status=%d (model=%s)",
                response.status_code,
                self._settings.stt_model,
            )
            raise ProviderError(
                f"Groq STT failed with HTTP {response.status_code}",
                status_code=response.status_code,
                retry_after=retry_after,
            )

        payload = response.json()
        text = payload.get("text", "")
        if not isinstance(text, str):
            raise ProviderError("Groq STT returned unexpected response format.")
        return text.strip()

    async def _post(
        self,
        url: str,
        *,
        headers: dict[str, str],
        data: dict[str, str],
        files: dict[str, tuple[str, bytes, str]],
    ) -> httpx.Response:
        timeout = httpx.Timeout(self._settings.stt_timeout_seconds)
        if self._client is not None:
            return await self._client.post(
                url, headers=headers, data=data, files=files, timeout=timeout
            )
        async with httpx.AsyncClient(timeout=timeout) as client:
            return await client.post(url, headers=headers, data=data, files=files)


def _parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        parsed = float(value.strip())
    except ValueError:
        return None
    return max(0.0, parsed)
