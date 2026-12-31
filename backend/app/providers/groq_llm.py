"""Groq LLM round-robin router with headroom tracking, fallback, and Prompt Guard."""

import logging
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx

from app.config import Settings
from app.providers.base import ChatMessage, LLMResponse, ProviderError, SafetyResult

logger = logging.getLogger("rumzhi.providers.groq_llm")

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
_UNCLOSED_THINK_RE = re.compile(r"<think>.*$", re.DOTALL)
_WINDOW_SECONDS = 60.0
_DEFAULT_429_COOLDOWN_SECONDS = 5.0


@dataclass
class _ModelUsage:
    """Sliding 60-second request/token counters and 429 cooldown state."""

    requests: deque[float] = field(default_factory=deque)
    tokens: deque[tuple[float, int]] = field(default_factory=deque)
    cooldown_until: float = 0.0

    def prune(self, now: float) -> None:
        cutoff = now - _WINDOW_SECONDS
        while self.requests and self.requests[0] <= cutoff:
            self.requests.popleft()
        while self.tokens and self.tokens[0][0] <= cutoff:
            self.tokens.popleft()

    def record(self, now: float, total_tokens: int) -> None:
        self.prune(now)
        self.requests.append(now)
        if total_tokens > 0:
            self.tokens.append((now, total_tokens))

    def headroom_ratio(self, now: float, rpm_limit: int, tpm_limit: int) -> float:
        self.prune(now)
        rpm_ratio = len(self.requests) / max(1, rpm_limit)
        token_sum = sum(tok for _, tok in self.tokens)
        tpm_ratio = token_sum / max(1, tpm_limit)
        return max(rpm_ratio, tpm_ratio)

    def snapshot(self, now: float) -> tuple[int, int]:
        self.prune(now)
        return len(self.requests), sum(tok for _, tok in self.tokens)


class GroqLLMRouter:
    """Round-robin Groq chat router preferring models with the most free-tier headroom."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._settings = settings
        self._client = client
        self._clock = clock or time.monotonic
        self._models = list(settings.llm_models)
        self._cursor = 0
        self._usage: dict[str, _ModelUsage] = {m: _ModelUsage() for m in self._models}

    def get_usage_snapshot(self) -> dict[str, tuple[int, int]]:
        """Return current 1-minute (requests, tokens) per configured model."""
        now = float(self._clock())
        return {model: usage.snapshot(now) for model, usage in self._usage.items()}

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
        model_override: str | None = None,
    ) -> LLMResponse:
        """Send chat completion across configured models with retry and fallback."""
        if not self._settings.groq_api_key.strip():
            return self._handle_exhausted(
                "GROQ_API_KEY is not configured.",
                raise_on_failure=raise_on_failure,
            )

        if model_override is not None:
            return await self._call_single_model(
                model_override,
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
                json_mode=json_mode,
                raise_on_failure=raise_on_failure,
            )

        if not self._models:
            return self._handle_exhausted(
                "No LLM_MODELS configured.",
                raise_on_failure=raise_on_failure,
            )

        tried: set[str] = set()
        max_attempts = max(1, self._settings.llm_max_retries + 1)
        last_error = "No models available."

        for _ in range(max_attempts):
            model = self._pick_next_model(tried)
            if model is None:
                break
            tried.add(model)

            try:
                return await self._request_model(
                    model,
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    json_mode=json_mode,
                )
            except ProviderError as exc:
                last_error = str(exc)
                if exc.status_code == 429:
                    cooldown = (
                        exc.retry_after
                        if exc.retry_after is not None and exc.retry_after > 0
                        else _DEFAULT_429_COOLDOWN_SECONDS
                    )
                    self._usage[model].cooldown_until = float(self._clock()) + cooldown
                    logger.warning(
                        "Groq LLM rate-limited (model=%s, retry_after=%.1fs)",
                        model,
                        cooldown,
                    )
                else:
                    logger.warning(
                        "Groq LLM attempt failed (model=%s, reason=%s)",
                        model,
                        last_error,
                    )

        return self._handle_exhausted(last_error, raise_on_failure=raise_on_failure)

    async def _call_single_model(
        self,
        model: str,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None,
        temperature: float | None,
        json_mode: bool,
        raise_on_failure: bool,
    ) -> LLMResponse:
        if model not in self._usage:
            self._usage[model] = _ModelUsage()
        try:
            return await self._request_model(
                model,
                messages,
                max_tokens=max_tokens,
                temperature=temperature,
                json_mode=json_mode,
            )
        except ProviderError as exc:
            if raise_on_failure:
                raise
            return self._handle_exhausted(str(exc), raise_on_failure=False)

    def _pick_next_model(self, tried: set[str]) -> str | None:
        now = float(self._clock())
        total = len(self._models)
        rotated = [self._models[(self._cursor + i) % total] for i in range(total)]
        eligible = [
            model
            for model in rotated
            if model not in tried and self._usage[model].cooldown_until <= now
        ]
        if not eligible:
            return None

        chosen = min(
            eligible,
            key=lambda m: self._usage[m].headroom_ratio(
                now, self._settings.llm_rpm_limit, self._settings.llm_tpm_limit
            ),
        )
        self._cursor = (self._models.index(chosen) + 1) % total
        return chosen

    async def _request_model(
        self,
        model: str,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None,
        temperature: float | None,
        json_mode: bool,
    ) -> LLMResponse:
        url = f"{self._settings.groq_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._settings.groq_api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, object] = {
            "model": model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": (
                max_tokens if max_tokens is not None else self._settings.llm_max_tokens
            ),
            "temperature": (
                temperature
                if temperature is not None
                else self._settings.llm_temperature
            ),
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        timeout = httpx.Timeout(self._settings.llm_timeout_seconds)
        try:
            if self._client is not None:
                response = await self._client.post(
                    url, headers=headers, json=body, timeout=timeout
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(url, headers=headers, json=body)
        except httpx.TimeoutException as exc:
            raise ProviderError(f"Timeout calling {model}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Transport error calling {model}: {type(exc).__name__}"
            ) from exc

        if response.status_code != 200:
            retry_after = _parse_retry_after(response.headers.get("retry-after"))
            raise ProviderError(
                f"HTTP {response.status_code} from {model}",
                status_code=response.status_code,
                retry_after=retry_after,
            )

        data = response.json()
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError(f"Empty choices returned by {model}")

        message = choices[0].get("message") or {}
        raw_text = message.get("content")
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise ProviderError(f"Empty text content returned by {model}")

        clean_text = _THINK_BLOCK_RE.sub("", raw_text)
        clean_text = _UNCLOSED_THINK_RE.sub("", clean_text).strip()
        if not clean_text:
            raise ProviderError(
                f"Model {model} returned only reasoning tokens without visible reply."
            )

        usage = data.get("usage") or {}
        total_tokens = int(usage.get("total_tokens") or 0)
        self._usage[model].record(float(self._clock()), total_tokens)
        logger.info("Groq LLM answered (model=%s, tokens=%d)", model, total_tokens)
        return LLMResponse(
            text=clean_text,
            model=model,
            total_tokens=total_tokens,
            is_fallback=False,
        )

    def _handle_exhausted(
        self, reason: str, *, raise_on_failure: bool
    ) -> LLMResponse:
        if raise_on_failure:
            raise ProviderError(reason)
        logger.error("All Groq LLM models unavailable (%s); returning fallback", reason)
        return LLMResponse(
            text=self._settings.llm_fallback_reply,
            model="fallback",
            total_tokens=0,
            is_fallback=True,
        )


class GroqPromptGuard:
    """Optional Llama Prompt Guard 2 classifier via Groq chat completions."""

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client

    async def check(self, text: str) -> SafetyResult:
        """Check user text for prompt injection when SAFETY_CHECK_ENABLED is true."""
        if not self._settings.safety_check_enabled:
            return SafetyResult(safe=True, raw_label="disabled")
        if not text.strip():
            return SafetyResult(safe=True, raw_label="empty")
        if not self._settings.groq_api_key.strip():
            raise ProviderError("GROQ_API_KEY is required when SAFETY_CHECK_ENABLED=true.")

        url = f"{self._settings.groq_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._settings.groq_api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._settings.safety_model,
            "messages": [{"role": "user", "content": text}],
            "max_tokens": 16,
            "temperature": 0.0,
        }
        timeout = httpx.Timeout(self._settings.safety_timeout_seconds)

        try:
            if self._client is not None:
                response = await self._client.post(
                    url, headers=headers, json=body, timeout=timeout
                )
            else:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Safety check failed: {type(exc).__name__}"
            ) from exc

        if response.status_code != 200:
            raise ProviderError(
                f"Safety check failed with HTTP {response.status_code}",
                status_code=response.status_code,
            )

        data = response.json()
        choices = data.get("choices") or []
        raw_label = str((choices[0].get("message") or {}).get("content") or "").strip()
        is_safe = _interpret_prompt_guard_output(raw_label)
        logger.info("Prompt Guard check completed (safe=%s)", is_safe)
        return SafetyResult(safe=is_safe, raw_label=raw_label)


def _interpret_prompt_guard_output(raw_label: str) -> bool:
    normalized = raw_label.strip().upper()
    if normalized in {"BENIGN", "SAFE", "0"}:
        return True
    if normalized in {"JAILBREAK", "MALICIOUS", "INJECTION", "UNSAFE", "1"}:
        return False
    try:
        score = float(normalized)
    except ValueError:
        return "BENIGN" in normalized or "SAFE" in normalized
    return score < 0.5


def _parse_retry_after(value: str | None) -> float | None:
    if not value:
        return None
    try:
        parsed = float(value.strip())
    except ValueError:
        return None
    return max(0.0, parsed)
