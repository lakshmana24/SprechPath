"""Content-addressed WAV audio cache with size-cap cleanup (oldest-first)."""

import hashlib
import logging
import re
from pathlib import Path

logger = logging.getLogger("sprechpath.audio_cache")

_VALID_CACHE_FILENAME_RE = re.compile(r"^[0-9a-f]{64}\.wav$")


def build_cache_filename(*, voice_id: str, length_scale: float, text: str) -> str:
    """Return deterministic `<sha256>.wav` cache filename for synthesis inputs."""
    canonical = f"{voice_id}\n{length_scale:.4f}\n{text.strip()}"
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return f"{digest}.wav"


def is_valid_cache_filename(filename: str) -> bool:
    """Validate strict 64-char lowercase hex SHA-256 WAV filename (blocks traversal)."""
    return bool(_VALID_CACHE_FILENAME_RE.match(filename))


def resolve_cached_audio_path(cache_dir: Path, filename: str) -> Path | None:
    """Return resolved WAV path if filename is strictly valid and stays inside cache_dir."""
    if not is_valid_cache_filename(filename):
        return None
    root = cache_dir.resolve()
    candidate = (root / filename).resolve()
    if candidate.parent != root:
        return None
    if not candidate.is_file() or candidate.stat().st_size == 0:
        return None
    return candidate


def enforce_cache_limit(
    cache_dir: Path,
    *,
    max_mb: int,
    preserve_path: Path | None = None,
) -> int:
    """Evict oldest cached `.wav` files until total cache size is within max_mb."""
    if max_mb <= 0 or not cache_dir.exists():
        return 0
    max_bytes = max_mb * 1024 * 1024
    preserved = preserve_path.resolve() if preserve_path is not None else None

    wav_files: list[tuple[float, int, Path]] = []
    total_bytes = 0
    for path in cache_dir.glob("*.wav"):
        if not path.is_file():
            continue
        stat = path.stat()
        total_bytes += stat.st_size
        wav_files.append((stat.st_mtime, stat.st_size, path))

    if total_bytes <= max_bytes:
        return 0

    wav_files.sort(key=lambda entry: entry[0])
    evicted = 0
    for _, size, path in wav_files:
        if total_bytes <= max_bytes:
            break
        if preserved is not None and path.resolve() == preserved:
            continue
        try:
            path.unlink()
            total_bytes -= size
            evicted += 1
        except OSError as exc:
            logger.warning("Failed to evict cached WAV %s: %s", path.name, exc)

    if evicted:
        logger.info(
            "Audio cache cleanup evicted %d file(s) (remaining_bytes=%d, limit_mb=%d)",
            evicted,
            total_bytes,
            max_mb,
        )
    return evicted
