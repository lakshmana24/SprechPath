"""Offline tests for M11 Piper worker wrapper, voice pool, caching, and audio endpoint."""

import json
import os
import struct
import sys
import wave
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect

from app import prompts
from app.audio_cache import build_cache_filename, enforce_cache_limit
from app.config import Settings
from app.main import create_app
from app.providers.base import ProviderError
from app.providers.tts_piper import PiperTTSProvider
from app.voices import VoiceSpec, assign_speaking_voices, scan_voice_pool

_BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _make_fake_voice_files(voices_dir: Path, voice_id: str, base_scale: float = 1.0) -> tuple[Path, Path]:
    voices_dir.mkdir(parents=True, exist_ok=True)
    onnx = voices_dir / f"{voice_id}.onnx"
    cfg = voices_dir / f"{voice_id}.onnx.json"
    onnx.write_bytes(b"fake-onnx")
    cfg.write_text(
        json.dumps({"inference": {"length_scale": base_scale}}),
        encoding="utf-8",
    )
    return onnx, cfg


def _write_fake_worker(script_path: Path, counter_file: Path, *, crash_first_synth: bool = False) -> None:
    crash_marker = script_path.parent / "crashed_once.flag"
    script_path.write_text(
        f"""import json, sys, wave
from pathlib import Path

counter_path = Path({str(counter_file)!r})
crash_marker = Path({str(crash_marker)!r})
crash_first = {crash_first_synth!r}

while True:
    raw = sys.stdin.readline()
    if not raw:
        break
    line = raw.strip()
    if not line:
        continue
    req = json.loads(line)
    op = req.get("op", "synth")
    req_id = req.get("id", "")
    if op == "info":
        out = {{"id": req_id, "ok": True, "piper_version": "fake-1.9.2", "python_version": "3.12.0"}}
    elif op == "preload":
        out = {{"id": req_id, "ok": True, "sample_rate": 22050}}
    elif op == "synth":
        if crash_first and not crash_marker.exists():
            crash_marker.write_text("1", encoding="utf-8")
            sys.stderr.write("simulated worker crash\\n")
            sys.stderr.flush()
            sys.exit(1)
        count = int(counter_path.read_text(encoding="utf-8")) if counter_path.exists() else 0
        counter_path.write_text(str(count + 1), encoding="utf-8")
        out_path = Path(req["output_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(22050)
            wf.writeframes(b"\\x00\\x00" * 4410)
        out = {{"id": req_id, "path": str(out_path), "duration_ms": 200}}
    else:
        out = {{"id": req_id, "error": f"bad op {{op}}"}}
    sys.stdout.write(json.dumps(out) + "\\n")
    sys.stdout.flush()
""",
        encoding="utf-8",
    )


def test_alembic_0003_adds_voice_columns_with_no_audio_columns(tmp_path: Path) -> None:
    """Migration 0003 adds voice_seed and voice_assignment_json with zero audio columns."""
    db_file = tmp_path / "m11_schema.db"
    alembic_cfg = Config(str(_BACKEND_ROOT / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "head")
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    inspector = inspect(engine)
    cols = {c["name"] for c in inspector.get_columns("sessions")}
    assert "voice_seed" in cols
    assert "voice_assignment_json" in cols
    assert all("audio" not in name and "wav" not in name for name in cols)
    engine.dispose()


def test_voice_pool_assignment_never_shares_voice_and_respects_gender(tmp_path: Path) -> None:
    """Examiner & Partner never get the same voice; seeded selection & neutral prompts hold."""
    voices_dir = tmp_path / "voices"
    _make_fake_voice_files(voices_dir, "de_DE-v1", 1.0)
    _make_fake_voice_files(voices_dir, "de_DE-v2", 1.0)
    _make_fake_voice_files(voices_dir, "de_DE-v3", 1.0)
    cfg_json = tmp_path / "voices.json"
    cfg_json.write_text(
        json.dumps(
            {
                "voices": [
                    {"id": "de_DE-v1", "display_name": "V1", "gender": "female", "enabled": True},
                    {"id": "de_DE-v2", "display_name": "V2", "gender": "unknown", "enabled": True},
                    {"id": "de_DE-v3", "display_name": "V3", "gender": "male", "enabled": False},
                ]
            }
        ),
        encoding="utf-8",
    )

    cfg = Settings(
        app_env="test",
        voices_dir=str(voices_dir),
        voices_config=str(cfg_json),
    )
    pool = scan_voice_pool(cfg)
    assert len(pool) == 3

    for seed in range(25):
        a = assign_speaking_voices(pool, cfg, seed=seed, piper_available=True)
        assert a.examiner.voice_id != a.partner.voice_id
        assert a.examiner.voice_id in {"de_DE-v1", "de_DE-v2"}
        assert a.partner.voice_id in {"de_DE-v1", "de_DE-v2"}

    first = assign_speaking_voices(pool, cfg, seed=12345, piper_available=True)
    second = assign_speaking_voices(pool, cfg, seed=12345, piper_available=True)
    assert first == second

    # Single enabled voice -> Partner degrades gracefully to browser TTS, never sharing voice
    single_pool = [v for v in pool if v.id == "de_DE-v2"]
    degraded = assign_speaking_voices(single_pool, cfg, seed=7, piper_available=True)
    assert degraded.examiner.voice_id == "de_DE-v2"
    assert degraded.examiner.tts_mode == "piper"
    assert degraded.partner.voice_id is None
    assert degraded.partner.tts_mode == "browser"
    assert degraded.partner.persona_name in cfg.partner_names_neutral

    neutral_prompt = prompts.build_partner_system_prompt(
        gender="unknown", name=degraded.partner.persona_name, max_words=25
    )
    assert degraded.partner.persona_name in neutral_prompt
    assert "Lukas" not in neutral_prompt
    assert "Mitkandidat" not in neutral_prompt


async def test_piper_provider_cache_hit_eviction_and_crash_restart(tmp_path: Path) -> None:
    """Fake worker verifies cache hits, FIFO-mtime eviction, and automatic crash recovery."""
    voices_dir = tmp_path / "voices"
    cache_dir = tmp_path / "audio_cache"
    onnx, cfg_path = _make_fake_voice_files(voices_dir, "de_DE-test-medium", 1.0)
    worker_script = tmp_path / "fake_worker.py"
    counter_file = tmp_path / "synth_count.txt"
    _write_fake_worker(worker_script, counter_file, crash_first_synth=True)

    cfg = Settings(
        app_env="test",
        voices_dir=str(voices_dir),
        audio_cache_dir=str(cache_dir),
        audio_cache_max_mb=1,
        piper_python=sys.executable,
        piper_length_scale_speaking=1.1,
    )
    spec = VoiceSpec(
        id="de_DE-test-medium",
        display_name="Test",
        gender="unknown",
        enabled=True,
        model_path=onnx,
        config_path=cfg_path,
        base_length_scale=1.0,
        config_length_scale=None,
    )
    provider = PiperTTSProvider(
        cfg,
        voice_pool=[spec],
        worker_script=worker_script,
        python_executable=sys.executable,
    )
    try:
        assert await provider.start() is True
        await provider.preload_voices(["de_DE-test-medium"])

        # First call crashes simulated worker -> raises ProviderError
        with pytest.raises(ProviderError):
            await provider.synthesize("Guten Tag!", role="examiner", voice_id="de_DE-test-medium")

        # Next call automatically spawns fresh worker and succeeds
        res1 = await provider.synthesize("Guten Tag!", role="examiner", voice_id="de_DE-test-medium")
        assert res1.audio_filename is not None
        assert res1.speak_in_browser is False
        assert int(counter_file.read_text(encoding="utf-8")) == 1

        # Second identical call hits cache without invoking worker
        res2 = await provider.synthesize("Guten Tag!", role="examiner", voice_id="de_DE-test-medium")
        assert res2.audio_filename == res1.audio_filename
        assert int(counter_file.read_text(encoding="utf-8")) == 1
    finally:
        await provider.close()

    # Eviction removes oldest file first when cache exceeds limit
    old_file = cache_dir / build_cache_filename(voice_id="v", length_scale=1.0, text="old")
    new_file = cache_dir / build_cache_filename(voice_id="v", length_scale=1.0, text="new")
    old_file.write_bytes(b"0" * (700 * 1024))
    new_file.write_bytes(b"1" * (700 * 1024))
    os.utime(old_file, (1000, 1000))
    os.utime(new_file, (2000, 2000))
    evicted = enforce_cache_limit(cache_dir, max_mb=1, preserve_path=new_file)
    assert evicted >= 1
    assert not old_file.exists()
    assert new_file.exists()


def test_audio_endpoint_requires_auth_and_blocks_traversal(tmp_path: Path) -> None:
    """GET /api/audio/{filename} validates cookie auth, strict hex filename, and cache bounds."""
    cache_dir = tmp_path / "audio_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    valid_name = build_cache_filename(voice_id="v1", length_scale=1.1, text="Hallo Welt")
    valid_wav = cache_dir / valid_name
    with wave.open(str(valid_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        wf.writeframes(struct.pack("<10h", *([0] * 10)))

    cfg = Settings(
        app_env="test",
        secret_key="audio-test-secret",
        invite_codes=["code1"],
        database_url=f"sqlite:///{(tmp_path / 'audio_api.db').as_posix()}",
        audio_cache_dir=str(cache_dir),
    )
    app = create_app(cfg)
    client = TestClient(app)

    assert client.get(f"/api/audio/{valid_name}").status_code == 401

    login = client.post("/api/login", json={"invite_code": "code1", "display_name": "Mira"})
    assert login.status_code == 200

    resp_norm = client.get("/api/audio/../.env")
    assert resp_norm.status_code in (400, 404)

    for bad_path in (
        "..%2F.env",
        "..%5Cfoo.wav",
        "not-a-sha256.wav",
        f"sub/{valid_name}",
        valid_name.replace(".wav", ".txt"),
    ):
        resp = client.get(f"/api/audio/{bad_path}")
        assert resp.status_code == 400, f"expected 400 for {bad_path}, got {resp.status_code}"

    missing_hex = "a" * 64 + ".wav"
    assert client.get(f"/api/audio/{missing_hex}").status_code == 404

    ok = client.get(f"/api/audio/{valid_name}")
    assert ok.status_code == 200
    assert ok.headers["content-type"].startswith("audio/wav")
    assert ok.content[:4] == b"RIFF"


async def test_piper_worker_preserves_utf8_umlauts_on_windows(tmp_path: Path) -> None:
    """Worker stdio stays UTF-8 so German umlauts (ä, ö, ü, ß) never become mojibake."""
    captured_text = tmp_path / "captured.txt"
    voices_dir = tmp_path / "voices"
    cache_dir = tmp_path / "audio_cache"
    onnx, cfg_path = _make_fake_voice_files(voices_dir, "de_DE-utf8-test", 1.0)
    worker_script = tmp_path / "utf8_worker.py"
    worker_script.write_text(
        f"""import json, sys, wave
from pathlib import Path

capture_path = Path({str(captured_text)!r})
while True:
    raw = sys.stdin.readline()
    if not raw:
        break
    line = raw.strip()
    if not line:
        continue
    req = json.loads(line)
    op = req.get("op", "synth")
    req_id = req.get("id", "")
    if op == "info":
        out = {{"id": req_id, "ok": True, "piper_version": "fake-utf8", "python_version": "3.12.0"}}
    else:
        capture_path.write_text(req["text"], encoding="utf-8")
        out_path = Path(req["output_path"])
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(out_path), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(22050)
            wf.writeframes(b"\\x00\\x00" * 2205)
        out = {{"id": req_id, "path": str(out_path), "duration_ms": 100}}
    sys.stdout.write(json.dumps(out, ensure_ascii=False) + "\\n")
    sys.stdout.flush()
""",
        encoding="utf-8",
    )
    cfg = Settings(
        app_env="test",
        voices_dir=str(voices_dir),
        audio_cache_dir=str(cache_dir),
        piper_python=sys.executable,
    )
    spec = VoiceSpec(
        id="de_DE-utf8-test",
        display_name="UTF8",
        gender="male",
        enabled=True,
        model_path=onnx,
        config_path=cfg_path,
        base_length_scale=1.0,
        config_length_scale=None,
    )
    sample = "Guten Tag! Ich bin eine deutsche Stimme für die Prüfung — Größe, Straße, schön."
    provider = PiperTTSProvider(
        cfg,
        voice_pool=[spec],
        worker_script=worker_script,
        python_executable=sys.executable,
    )
    try:
        assert await provider.start() is True
        await provider.synthesize(sample, role="examiner", voice_id="de_DE-utf8-test")
    finally:
        await provider.close()

    assert captured_text.read_text(encoding="utf-8") == sample
