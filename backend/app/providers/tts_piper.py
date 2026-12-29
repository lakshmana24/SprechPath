"""Async local Piper TTS provider backed by a persistent PIPER_PYTHON worker."""

import asyncio
import json
import logging
import wave
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.audio_cache import (
    build_cache_filename,
    enforce_cache_limit,
    resolve_cached_audio_path,
)
from app.config import Settings, get_settings, resolve_repo_path
from app.providers.base import ProviderError, TTSResult
from app.voices import VoiceSpec, scan_voice_pool

logger = logging.getLogger("rumzhi.tts.piper")

_DEFAULT_WORKER_SCRIPT = Path(__file__).resolve().parents[1] / "piper_worker.py"


def _read_wav_duration_ms(wav_path: Path) -> int | None:
    try:
        with wave.open(str(wav_path), "rb") as wav_in:
            frames = wav_in.getnframes()
            rate = wav_in.getframerate() or 22050
            return max(1, round((frames / rate) * 1000))
    except Exception:
        return None


class PiperTTSProvider:
    """Async wrapper over a long-lived Piper subprocess with WAV caching and auto-restart."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        voice_pool: list[VoiceSpec] | None = None,
        worker_script: Path | None = None,
        python_executable: str | None = None,
    ) -> None:
        cfg = settings or get_settings()
        self.settings = cfg
        self.cache_dir = resolve_repo_path(cfg.audio_cache_dir)
        self.worker_script = worker_script or _DEFAULT_WORKER_SCRIPT
        raw_python = (
            python_executable
            if python_executable is not None
            else cfg.piper_python.strip()
        )
        self._python_path = resolve_repo_path(raw_python) if raw_python else None
        self._pool: list[VoiceSpec] = (
            voice_pool if voice_pool is not None else scan_voice_pool(cfg)
        )
        self._voices_by_id: dict[str, VoiceSpec] = {v.id: v for v in self._pool}
        self._process: asyncio.subprocess.Process | None = None
        self._worker_loop: asyncio.AbstractEventLoop | None = None
        self._lock = asyncio.Lock()
        self._available = False
        self._unavailable_reason: str | None = None
        self._piper_version: str | None = None

    @property
    def voice_pool(self) -> list[VoiceSpec]:
        """Return discovered voices."""
        return self._pool

    @property
    def available(self) -> bool:
        """Whether Piper is configured and ready (or started cleanly)."""
        return self._available

    @property
    def unavailable_reason(self) -> str | None:
        """Human-readable explanation when Piper fell back to browser TTS."""
        return self._unavailable_reason

    def refresh_voice_pool(self, pool: list[VoiceSpec] | None = None) -> None:
        """Refresh voice metadata index from disk."""
        self._pool = pool if pool is not None else scan_voice_pool(self.settings)
        self._voices_by_id = {v.id: v for v in self._pool}

    def get_voice(self, voice_id: str) -> VoiceSpec | None:
        """Look up a discovered voice by ID."""
        return self._voices_by_id.get(voice_id)

    async def start(self) -> bool:
        """Verify PIPER_PYTHON, start worker subprocess, and log Piper version."""
        if self._python_path is None:
            self._available = False
            self._unavailable_reason = (
                "PIPER_PYTHON is not configured; using browser TTS."
            )
            logger.warning(self._unavailable_reason)
            return False

        if not self._python_path.is_file():
            self._available = False
            self._unavailable_reason = (
                f"PIPER_PYTHON executable not found at {self._python_path}; using browser TTS."
            )
            logger.warning(self._unavailable_reason)
            return False

        if not self._pool:
            self._available = False
            self._unavailable_reason = (
                "No valid Piper voices found in VOICES_DIR; using browser TTS."
            )
            logger.warning(self._unavailable_reason)
            return False

        try:
            async with self._lock:
                await self._ensure_worker_locked()
                info = await self._rpc_locked({"op": "info"})
            self._piper_version = str(info.get("piper_version", "unknown"))
            self._available = True
            self._unavailable_reason = None
            logger.info(
                "Piper worker ready (piper_version=%s, python=%s, voices=%d, length_scale_speaking=%.2f)",
                self._piper_version,
                info.get("python_version", "unknown"),
                sum(1 for v in self._pool if v.enabled),
                self.settings.piper_length_scale_speaking,
            )
            return True
        except Exception as exc:
            self._available = False
            self._unavailable_reason = (
                f"Piper worker failed to start ({exc}); falling back to browser TTS."
            )
            logger.warning(self._unavailable_reason)
            await self.close()
            return False

    async def _ensure_worker_locked(self) -> asyncio.subprocess.Process:
        running_loop = asyncio.get_running_loop()
        if self._process is not None and self._worker_loop is not running_loop:
            if self._process.returncode is None:
                try:
                    self._process.kill()
                except Exception:
                    pass
            self._process = None
            self._worker_loop = None

        if self._process is not None and self._process.returncode is None:
            return self._process
        if self._python_path is None or not self._python_path.is_file():
            raise ProviderError("PIPER_PYTHON executable is missing or unconfigured.")
        if not self.worker_script.is_file():
            raise ProviderError(f"Piper worker script missing: {self.worker_script}")

        if self._process is not None:
            logger.warning(
                "Restarting exited Piper worker (previous_returncode=%s)",
                self._process.returncode,
            )

        self._process = await asyncio.create_subprocess_exec(
            str(self._python_path),
            "-X",
            "utf8",
            "-u",
            str(self.worker_script),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        self._worker_loop = running_loop
        return self._process

    async def _kill_worker_locked(self) -> None:
        proc = self._process
        self._process = None
        if proc is None:
            return
        if proc.returncode is None:
            proc.kill()
            try:
                await asyncio.wait_for(proc.wait(), timeout=2.0)
            except asyncio.TimeoutError:
                pass

    async def _rpc_locked(self, payload: dict[str, Any]) -> dict[str, Any]:
        proc = await self._ensure_worker_locked()
        if proc.stdin is None or proc.stdout is None:
            raise ProviderError("Piper worker stdio pipes are unavailable.")

        req_id = str(payload.get("id") or uuid4().hex)
        request_body = dict(payload)
        request_body["id"] = req_id
        encoded = (json.dumps(request_body, ensure_ascii=False) + "\n").encode("utf-8")

        try:
            proc.stdin.write(encoded)
            await proc.stdin.drain()
            raw_reply = await asyncio.wait_for(
                proc.stdout.readline(),
                timeout=self.settings.piper_timeout_seconds,
            )
        except asyncio.TimeoutError as exc:
            await self._kill_worker_locked()
            raise ProviderError(
                f"Piper synthesis timed out after {self.settings.piper_timeout_seconds}s"
            ) from exc
        except (BrokenPipeError, ConnectionResetError, OSError, RuntimeError, AttributeError) as exc:
            await self._kill_worker_locked()
            raise ProviderError(f"Piper worker pipe failed: {exc}") from exc

        if not raw_reply:
            stderr_msg = ""
            if proc.stderr is not None:
                try:
                    stderr_bytes = await asyncio.wait_for(proc.stderr.read(), timeout=0.5)
                    stderr_msg = stderr_bytes.decode("utf-8", errors="replace").strip()
                except Exception:
                    stderr_msg = ""
            await self._kill_worker_locked()
            raise ProviderError(
                f"Piper worker exited unexpectedly ({stderr_msg or 'EOF on stdout'})"
            )

        try:
            reply = json.loads(raw_reply.decode("utf-8"))
        except json.JSONDecodeError as exc:
            await self._kill_worker_locked()
            raise ProviderError(f"Invalid JSON from Piper worker: {exc}") from exc

        if "error" in reply:
            raise ProviderError(str(reply["error"]))
        return reply

    async def preload_voices(self, voice_ids: list[str]) -> None:
        """Warm up selected voices inside the Piper worker at session start."""
        if not voice_ids or self._python_path is None or not self._python_path.is_file():
            return
        unique_ids = [vid for vid in dict.fromkeys(voice_ids) if vid in self._voices_by_id]
        if not unique_ids:
            return
        try:
            async with self._lock:
                for vid in unique_ids:
                    spec = self._voices_by_id[vid]
                    await self._rpc_locked(
                        {
                            "op": "preload",
                            "model_path": str(spec.model_path),
                            "config_path": str(spec.config_path),
                        }
                    )
        except ProviderError as exc:
            logger.warning("Piper voice preload failed (%s): %s", unique_ids, exc)

    async def synthesize_to_path(
        self,
        *,
        text: str,
        voice_id: str,
        output_path: Path,
        context_length_scale: float | None = None,
    ) -> int:
        """Synthesize text directly to output_path (used by cache miss & audition CLI)."""
        spec = self._voices_by_id.get(voice_id)
        if spec is None:
            raise ProviderError(f"Unknown Piper voice ID: {voice_id}")
        clean_text = text.strip()
        if not clean_text:
            raise ProviderError("Cannot synthesize empty text.")

        length_scale = spec.effective_length_scale(
            context_length_scale
            if context_length_scale is not None
            else self.settings.piper_length_scale_speaking
        )
        async with self._lock:
            reply = await self._rpc_locked(
                {
                    "op": "synth",
                    "voice": spec.id,
                    "model_path": str(spec.model_path),
                    "config_path": str(spec.config_path),
                    "text": clean_text,
                    "length_scale": length_scale,
                    "output_path": str(output_path),
                }
            )
        return int(reply.get("duration_ms") or _read_wav_duration_ms(output_path) or 0)

    async def synthesize(
        self,
        text: str,
        *,
        role: str = "partner",
        voice_id: str | None = None,
        context_length_scale: float | None = None,
    ) -> TTSResult:
        """Synthesize text into AUDIO_CACHE_DIR, returning cached filename or falling back cleanly."""
        clean_text = text.strip()
        if not clean_text:
            return TTSResult(audio_bytes=None, mime_type=None, speak_in_browser=False)

        target_voice_id = voice_id
        if target_voice_id is None:
            enabled = [v for v in self._pool if v.enabled]
            if not enabled:
                raise ProviderError("No enabled Piper voices available.")
            idx = 0 if role == "examiner" or len(enabled) == 1 else 1
            target_voice_id = enabled[idx].id

        spec = self._voices_by_id.get(target_voice_id)
        if spec is None:
            raise ProviderError(f"Unknown Piper voice ID: {target_voice_id}")

        effective_scale = spec.effective_length_scale(
            context_length_scale
            if context_length_scale is not None
            else self.settings.piper_length_scale_speaking
        )
        cache_filename = build_cache_filename(
            voice_id=spec.id,
            length_scale=effective_scale,
            text=clean_text,
        )
        cached = resolve_cached_audio_path(self.cache_dir, cache_filename)
        if cached is not None:
            return TTSResult(
                audio_bytes=None,
                mime_type="audio/wav",
                speak_in_browser=False,
                audio_filename=cache_filename,
                duration_ms=_read_wav_duration_ms(cached),
            )

        self.cache_dir.mkdir(parents=True, exist_ok=True)
        out_path = (self.cache_dir / cache_filename).resolve()
        duration_ms = await self.synthesize_to_path(
            text=clean_text,
            voice_id=spec.id,
            output_path=out_path,
            context_length_scale=context_length_scale,
        )
        enforce_cache_limit(
            self.cache_dir,
            max_mb=self.settings.audio_cache_max_mb,
            preserve_path=out_path,
        )
        return TTSResult(
            audio_bytes=None,
            mime_type="audio/wav",
            speak_in_browser=False,
            audio_filename=cache_filename,
            duration_ms=duration_ms,
        )

    async def close(self) -> None:
        """Terminate the background Piper worker cleanly."""
        async with self._lock:
            proc = self._process
            self._process = None
            if proc is None:
                return
            if proc.returncode is None and proc.stdin is not None:
                try:
                    proc.stdin.close()
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(proc.wait(), timeout=2.0)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()
