"""Standalone long-lived Piper TTS worker process (run under PIPER_PYTHON)."""

import importlib.metadata
import io
import json
import os
import sys
import wave
from pathlib import Path
from typing import Any

try:
    from piper_tts.voice import PiperVoice, SynthesisConfig  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - older piper-tts fallback
    from piper.voice import PiperVoice, SynthesisConfig  # type: ignore[import-not-found]


def _get_piper_version() -> str:
    try:
        return importlib.metadata.version("piper-tts")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


def _load_voice(
    cache: dict[str, Any],
    *,
    model_path: str,
    config_path: str | None,
) -> Any:
    resolved_model = str(Path(model_path).resolve())
    voice = cache.get(resolved_model)
    if voice is None:
        resolved_cfg = str(Path(config_path).resolve()) if config_path else None
        voice = PiperVoice.load(resolved_model, config_path=resolved_cfg)
        cache[resolved_model] = voice
    return voice


def _synthesize_to_wav(
    voice: Any,
    *,
    text: str,
    length_scale: float | None,
    output_path: str,
) -> tuple[str, int]:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out.with_name(f"{out.name}.tmp.{os.getpid()}")

    syn_cfg = SynthesisConfig(length_scale=length_scale) if length_scale else None
    try:
        with wave.open(str(tmp_path), "wb") as wav_out:
            voice.synthesize_wav(text, wav_out, syn_config=syn_cfg)
        with wave.open(str(tmp_path), "rb") as wav_in:
            frames = wav_in.getnframes()
            rate = wav_in.getframerate() or 22050
            duration_ms = max(1, round((frames / rate) * 1000))
        os.replace(tmp_path, out)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
    return str(out), duration_ms


def main() -> int:
    """Process newline-delimited JSON synthesis requests from stdin until EOF."""
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    loaded_voices: dict[str, Any] = {}
    piper_version = _get_piper_version()

    while True:
        raw_line = sys.stdin.readline()
        if not raw_line:
            break
        line = raw_line.strip()
        if not line:
            continue

        req_id = ""
        try:
            req = json.loads(line)
            req_id = str(req.get("id", ""))
            op = str(req.get("op", "synth"))

            if op == "info":
                reply: dict[str, Any] = {
                    "id": req_id,
                    "ok": True,
                    "piper_version": piper_version,
                    "python_version": sys.version.split()[0],
                    "length_scale_direction": "higher_is_slower",
                }
            elif op == "preload":
                model_path = str(req.get("model_path") or req.get("voice") or "")
                config_path = req.get("config_path")
                if not model_path:
                    raise ValueError("Missing model_path")
                already_loaded = str(Path(model_path).resolve()) in loaded_voices
                voice = _load_voice(
                    loaded_voices,
                    model_path=model_path,
                    config_path=str(config_path) if config_path else None,
                )
                if not already_loaded:
                    # Warm espeak-ng and ONNX Runtime once during session preload.
                    with wave.open(io.BytesIO(), "wb") as warmup_wav:
                        voice.synthesize_wav("Hallo.", warmup_wav)
                sample_rate = getattr(getattr(voice, "config", None), "sample_rate", None)
                reply = {
                    "id": req_id,
                    "ok": True,
                    "sample_rate": sample_rate,
                }
            elif op == "synth":
                model_path = str(req.get("model_path") or req.get("voice") or "")
                config_path = req.get("config_path")
                text = str(req.get("text", "")).strip()
                output_path = str(req.get("output_path", ""))
                raw_scale = req.get("length_scale")
                length_scale = float(raw_scale) if raw_scale is not None else None
                if not model_path or not text or not output_path:
                    raise ValueError("Missing required synth parameters")

                voice = _load_voice(
                    loaded_voices,
                    model_path=model_path,
                    config_path=str(config_path) if config_path else None,
                )
                written_path, duration_ms = _synthesize_to_wav(
                    voice,
                    text=text,
                    length_scale=length_scale,
                    output_path=output_path,
                )
                reply = {
                    "id": req_id,
                    "path": written_path,
                    "duration_ms": duration_ms,
                }
            else:
                raise ValueError(f"Unsupported worker op: {op}")
        except Exception as exc:
            reply = {
                "id": req_id,
                "error": f"{type(exc).__name__}: {exc}",
            }

        sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
        sys.stdout.flush()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
