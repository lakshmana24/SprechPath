"""CLI utility for inspecting voices and synthesizing audition WAV samples."""

import argparse
import asyncio
import sys

from app.config import Settings, get_settings, resolve_repo_path
from app.profiles import get_default_profile
from app.providers.base import ProviderError
from app.providers.tts_piper import PiperTTSProvider
from app.voices import scan_voice_pool

AUDITION_SENTENCE = get_default_profile(get_settings()).prompts.audition_sentence


async def _run_audition(settings: Settings, text: str) -> int:
    pool = scan_voice_pool(settings)
    if not pool:
        sys.stderr.write("No valid voices found in VOICES_DIR.\n")
        return 1

    provider = PiperTTSProvider(settings, voice_pool=pool)
    ok = await provider.start()
    if not ok:
        sys.stderr.write(f"ERROR: {provider.unavailable_reason}\n")
        return 1

    audition_dir = resolve_repo_path(settings.audio_cache_dir) / "audition"
    audition_dir.mkdir(parents=True, exist_ok=True)
    try:
        for spec in pool:
            out_path = audition_dir / f"{spec.id}.wav"
            try:
                duration_ms = await provider.synthesize_to_path(
                    text=text,
                    voice_id=spec.id,
                    output_path=out_path,
                    context_length_scale=settings.piper_length_scale_speaking,
                )
                sys.stdout.write(
                    f"[OK] {spec.id} (gender={spec.gender}, enabled={spec.enabled}, "
                    f"scale={spec.effective_length_scale(settings.piper_length_scale_speaking):.2f}, "
                    f"duration={duration_ms}ms) -> {out_path}\n"
                )
            except ProviderError as exc:
                sys.stderr.write(f"[ERR] {spec.id}: {exc}\n")
                return 1
    finally:
        await provider.close()

    sys.stdout.write(
        "\nListen to the files above and set 'gender' ('female' or 'male') in "
        f"{resolve_repo_path(settings.voices_config)}\n"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    """Entrypoint for `python -m app.tools.voices`."""
    parser = argparse.ArgumentParser(prog="python -m app.tools.voices")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="List discovered Piper voices and config metadata")
    p_aud = sub.add_parser(
        "audition", help="Synthesize one A2 sample WAV per voice into audio_cache/audition/"
    )
    p_aud.add_argument("--text", default=AUDITION_SENTENCE)

    args = parser.parse_args(argv)
    settings = get_settings()

    if args.command == "list":
        pool = scan_voice_pool(settings)
        if not pool:
            sys.stdout.write("No voices found.\n")
            return 0
        for spec in pool:
            sys.stdout.write(
                f"{spec.id}: display='{spec.display_name}' gender={spec.gender} "
                f"enabled={spec.enabled} base_scale={spec.base_length_scale}\n"
            )
        return 0

    if args.command == "audition":
        return asyncio.run(_run_audition(settings, args.text))

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
