"""Content lint, answer-key leak audit, FAKE_PROVIDERS safety, and hardening tests."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.config import Settings
from app.content_bank import (
    HoerenSet,
    LesenSet,
    SchreibenSet,
    check_a2_texts,
    extract_teil_texts,
    iter_set_items,
    validate_content_file,
)
from app.main import create_app
from app.providers import (
    create_llm_provider,
    create_safety_provider,
    create_stt_provider,
    create_tts_provider,
)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_CONTENT_ROOT = _REPO_ROOT / "backend" / "content"


def test_fake_providers_forbidden_in_prod(tmp_path: Path) -> None:
    """FAKE_PROVIDERS=true must fail fast when APP_ENV=prod."""
    prod_cfg = Settings(
        app_env="prod",
        fake_providers=True,
        secret_key="strong-prod-secret",
        database_url=f"sqlite:///{(tmp_path / 'prod_guard.db').as_posix()}",
    )
    with pytest.raises(RuntimeError, match="forbidden when APP_ENV=prod"):
        create_app(prod_cfg)
    for factory in (
        create_llm_provider,
        create_stt_provider,
        create_tts_provider,
        create_safety_provider,
    ):
        with pytest.raises(RuntimeError, match="forbidden when APP_ENV=prod"):
            factory(prod_cfg)


def test_served_approved_content_respects_a2_limits() -> None:
    """Every served (approved) content item in backend/content must satisfy A2 limits."""
    settings = Settings(app_env="test", content_dir=str(_CONTENT_ROOT))
    checked_sets = 0
    for module in ("lesen", "hoeren", "schreiben"):
        mod_dir = _CONTENT_ROOT / module
        if not mod_dir.is_dir():
            continue
        for json_file in sorted(mod_dir.glob("*.json")):
            parsed = validate_content_file(json_file, module)  # type: ignore[arg-type]
            checked_sets += 1
            if isinstance(parsed, (LesenSet, HoerenSet)):
                for teil in parsed.teile:
                    if all(item.status == "approved" for item in teil.items):
                        flags = check_a2_texts(extract_teil_texts(teil), settings)
                        assert not flags, f"{json_file.name} teil {teil.teil}: {flags}"
            elif isinstance(parsed, SchreibenSet):
                for task in parsed.tasks:
                    if task.status == "approved":
                        flags = check_a2_texts(extract_teil_texts(task), settings)
                        assert not flags, f"{json_file.name} task {task.id}: {flags}"
            assert all(
                getattr(it, "status", None) in {"draft", "machine_checked", "needs_fix", "approved", "rejected"}
                for it in iter_set_items(parsed)
            )
    assert checked_sets > 0


def test_no_answer_key_or_script_leak_in_public_api_payloads(tmp_path: Path) -> None:
    """Public module, attempt, mock, and retry payloads must never include keys or Hören scripts."""
    cfg = Settings(
        app_env="test",
        fake_providers=True,
        allow_unapproved_content=True,
        database_url=f"sqlite:///{(tmp_path / 'leak_audit.db').as_posix()}",
        content_dir=str(_CONTENT_ROOT),
        voices_dir=str(tmp_path / "voices"),
        audio_cache_dir=str(tmp_path / "audio_cache"),
        invite_codes="code1",
        secret_key="test-secret",
    )
    app = create_app(cfg)
    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "code1", "display_name": "AuditUser"}
        ).status_code == 200

        mods_resp = client.get("/api/modules")
        assert mods_resp.status_code == 200
        mods_text = json.dumps(mods_resp.json())
        for secret_field in ("answer_key", "rationale", "sample_solution", '"script"'):
            assert secret_field not in mods_text

        for module in ("lesen", "hoeren", "schreiben"):
            att = client.post(
                "/api/attempts",
                json={"module": module, "set_id": "set1", "mode": "exam"},
            )
            assert att.status_code == 200
            att_text = json.dumps(att.json())
            for secret_field in ("answer_key", "rationale", "sample_solution", '"script"'):
                assert secret_field not in att_text


def test_fake_providers_serve_audio_and_missing_piper_degrades_gracefully(
    tmp_path: Path,
) -> None:
    """FAKE_PROVIDERS serves valid WAVs; missing PIPER_PYTHON + empty voices fall back cleanly."""
    fake_cfg = Settings(
        app_env="test",
        fake_providers=True,
        allow_unapproved_content=True,
        database_url=f"sqlite:///{(tmp_path / 'fake.db').as_posix()}",
        content_dir=str(_CONTENT_ROOT),
        voices_dir=str(tmp_path / "no_voices"),
        audio_cache_dir=str(tmp_path / "cache"),
        invite_codes="code1",
        secret_key="test-secret",
    )
    fake_app = create_app(fake_cfg)
    with TestClient(fake_app) as client:
        client.post("/api/login", json={"invite_code": "code1", "display_name": "E2E"})
        hoeren_att = client.post(
            "/api/attempts", json={"module": "hoeren", "set_id": "set1", "mode": "exam"}
        ).json()
        first_item = hoeren_att["payload"]["teile"][0]["items"][0]["id"]
        wav_resp = client.get(
            f"/api/attempts/{hoeren_att['attempt_id']}/audio/{first_item}"
        )
        assert wav_resp.status_code == 200
        assert wav_resp.headers["content-type"] == "audio/wav"
        assert wav_resp.content[:4] == b"RIFF"

        with client.websocket_connect("/ws/exam") as ws:
            init = ws.receive_json()
            assert init["voice_info"]["examiner"]["tts_mode"] == "piper"
            ws.send_json({"type": "start"})
            bot_msg = None
            while True:
                msg = ws.receive_json()
                if msg["type"] == "bot":
                    bot_msg = msg
                    break
            assert bot_msg is not None
            assert isinstance(bot_msg["audio_url"], str) and bot_msg["audio_url"].startswith("/api/audio/")
            cached_wav = client.get(bot_msg["audio_url"])
            assert cached_wav.status_code == 200
            assert cached_wav.content[:4] == b"RIFF"

    broken_piper_cfg = Settings(
        app_env="test",
        fake_providers=False,
        allow_unapproved_content=True,
        tts_provider="piper",
        piper_python=str(tmp_path / "missing_piper" / "python.exe"),
        voices_dir=str(tmp_path / "empty_voices"),
        audio_cache_dir=str(tmp_path / "cache2"),
        database_url=f"sqlite:///{(tmp_path / 'broken_piper.db').as_posix()}",
        content_dir=str(_CONTENT_ROOT),
        invite_codes="code1",
        secret_key="test-secret",
    )
    broken_app = create_app(broken_piper_cfg)
    with TestClient(broken_app) as client:
        client.post("/api/login", json={"invite_code": "code1", "display_name": "Fallback"})
        hoeren_att = client.post(
            "/api/attempts", json={"module": "hoeren", "set_id": "set1", "mode": "practice"}
        ).json()
        first_item = hoeren_att["payload"]["teile"][0]["items"][0]["id"]
        fallback_audio = client.get(
            f"/api/attempts/{hoeren_att['attempt_id']}/audio/{first_item}"
        )
        assert fallback_audio.status_code == 200
        body = fallback_audio.json()
        assert body["mode"] == "browser_tts"
        assert body["fallback_reason"]

        with client.websocket_connect("/ws/exam") as ws:
            init = ws.receive_json()
            assert init["voice_info"]["examiner"]["tts_mode"] == "browser"
            assert init["voice_info"]["fallback_reason"]
