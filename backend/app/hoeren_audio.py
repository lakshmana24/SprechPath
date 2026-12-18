"""Pure-Python multi-speaker WAV stitching and caching for Hören audio clips."""

from array import array
import hashlib
import logging
import os
from pathlib import Path
import tempfile
import wave

from app.audio_cache import enforce_cache_limit, resolve_cached_audio_path
from app.config import Settings, resolve_repo_path
from app.content_bank import ScriptTurn
from app.providers.tts_piper import PiperTTSProvider

logger = logging.getLogger("sprechpath.hoeren_audio")

_TARGET_SAMPLE_RATE = 22050


def _read_mono_pcm16(wav_path: Path) -> tuple[int, array]:
    """Read a mono/stereo 16-bit PCM WAV into (sample_rate, signed-16-bit mono array)."""
    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        rate = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    if sampwidth != 2:
        raise ValueError(f"Unsupported WAV sample width {sampwidth} in {wav_path.name}")
    samples = array("h")
    samples.frombytes(raw)
    if channels == 2:
        mono = array("h", ((samples[i] + samples[i + 1]) // 2 for i in range(0, len(samples) - 1, 2)))
        return rate, mono
    if channels != 1:
        raise ValueError(f"Unsupported channel count {channels} in {wav_path.name}")
    return rate, samples


def _resample_linear(samples: array, src_rate: int, dst_rate: int) -> array:
    """Pure-Python linear resampler for 16-bit PCM (handles mixed 16k/22.05k Piper voices)."""
    if src_rate == dst_rate or not samples:
        return samples
    out_len = max(1, round(len(samples) * dst_rate / src_rate))
    ratio = src_rate / dst_rate
    last_idx = len(samples) - 1
    out = array("h")
    for idx in range(out_len):
        pos = idx * ratio
        left = int(pos)
        if left >= last_idx:
            out.append(samples[last_idx])
        else:
            frac = pos - left
            val = round(samples[left] * (1.0 - frac) + samples[left + 1] * frac)
            out.append(max(-32768, min(32767, val)))
    return out


def stitch_pcm_turns(
    turn_wavs: list[Path],
    *,
    pause_ms: int,
    out_path: Path,
    target_rate: int = _TARGET_SAMPLE_RATE,
) -> int:
    """Concatenate per-turn WAVs with silence padding into a uniform 16-bit mono WAV."""
    combined = array("h")
    silence_frames = max(0, round(target_rate * pause_ms / 1000.0))
    silence = array("h", [0]) * silence_frames

    for idx, wav_path in enumerate(turn_wavs):
        src_rate, samples = _read_mono_pcm16(wav_path)
        resampled = _resample_linear(samples, src_rate, target_rate)
        combined.extend(resampled)
        if idx < len(turn_wavs) - 1 and silence_frames > 0:
            combined.extend(silence)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(f"{out_path.name}.tmp.{os.getpid()}")
    try:
        with wave.open(str(tmp_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(target_rate)
            wf.writeframes(combined.tobytes())
        os.replace(tmp_path, out_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise

    return max(1, round((len(combined) / target_rate) * 1000))


def build_hoeren_clip_filename(
    *,
    clip_id: str,
    turns: list[ScriptTurn],
    speaker_voices: dict[str, str | None],
    context_scale: float,
    pause_between_turns_ms: int,
) -> str:
    """Compute content-addressed `<sha256>.wav` cache name for a stitched Hören clip."""
    parts = [
        clip_id,
        f"scale={context_scale:.4f}",
        f"pause={pause_between_turns_ms}",
    ]
    for turn in turns:
        spk = turn.speaker.strip() or "Sprecher"
        voice_id = speaker_voices.get(spk) or ""
        parts.append(f"{spk}|{voice_id}|{turn.text.strip()}")
    digest = hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()
    return f"{digest}.wav"


async def synthesize_hoeren_clip(
    *,
    clip_id: str,
    turns: list[ScriptTurn],
    speaker_voices: dict[str, str | None],
    piper: PiperTTSProvider,
    settings: Settings,
) -> tuple[Path, str]:
    """Return cached or freshly synthesized multi-turn WAV path and filename."""
    cache_dir = resolve_repo_path(settings.audio_cache_dir)
    cache_filename = build_hoeren_clip_filename(
        clip_id=clip_id,
        turns=turns,
        speaker_voices=speaker_voices,
        context_scale=settings.piper_length_scale_hoeren,
        pause_between_turns_ms=settings.hoeren_pause_between_turns_ms,
    )
    cached = resolve_cached_audio_path(cache_dir, cache_filename)
    if cached is not None:
        return cached, cache_filename

    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = (cache_dir / cache_filename).resolve()

    turn_wavs: list[Path] = []
    with tempfile.TemporaryDirectory(prefix="hoeren_turns_") as tmp_dir:
        tmp_root = Path(tmp_dir)
        for idx, turn in enumerate(turns):
            spk = turn.speaker.strip() or "Sprecher"
            voice_id = speaker_voices.get(spk)
            if not voice_id:
                raise RuntimeError(f"No Piper voice assigned for speaker '{spk}' in {clip_id}")
            result = await piper.synthesize(
                turn.text,
                voice_id=voice_id,
                context_length_scale=settings.piper_length_scale_hoeren,
            )
            if result.audio_filename:
                cached_turn = resolve_cached_audio_path(cache_dir, result.audio_filename)
                if cached_turn is not None:
                    turn_wavs.append(cached_turn)
                    continue
            fallback_path = tmp_root / f"turn_{idx}.wav"
            await piper.synthesize_to_path(
                text=turn.text,
                voice_id=voice_id,
                output_path=fallback_path,
                context_length_scale=settings.piper_length_scale_hoeren,
            )
            turn_wavs.append(fallback_path)

        duration_ms = stitch_pcm_turns(
            turn_wavs,
            pause_ms=settings.hoeren_pause_between_turns_ms,
            out_path=out_path,
        )
    enforce_cache_limit(
        cache_dir,
        max_mb=settings.audio_cache_max_mb,
        preserve_path=out_path,
    )
    logger.info(
        "Rendered Hören clip %s (%d turn(s), %d ms)",
        clip_id,
        len(turns),
        duration_ms,
    )
    return out_path, cache_filename
