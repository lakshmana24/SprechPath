"""Hardening tests for production log hygiene, size limits, and provider outages."""

from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.base import ProviderError
from app.providers.groq_llm import GroqLLMRouter
from app.providers.tts_piper import PiperTTSProvider
from app.tools.check_providers import build_test_wav


class _FailingSTT:
    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        raise ProviderError("Groq Whisper 503 outage", status_code=503)


def _login(app) -> TestClient:
    client = TestClient(app)
    res = client.post(
        "/api/login",
        json={"invite_code": "code1", "display_name": "Lukas"},
    )
    assert res.status_code == 200
    return client


def test_prod_logging_suppresses_transcript_text_at_info(
    capsys, tmp_path: Path
) -> None:
    """When APP_ENV=prod (or LOG_TRANSCRIPTS_AT_INFO=false), user text never appears in logs."""
    db_url = f"sqlite:///{(tmp_path / 'prod_log.db').as_posix()}"
    secret_phrase = "Geheimer Satz aus Berlin"

    transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "Danke, bitte weiter."}}],
                "usage": {"total_tokens": 15},
            },
        )
    )
    mock_http = httpx.AsyncClient(transport=transport)
    cfg = Settings(
        app_env="prod",
        cookie_secure=False,
        secret_key="strong-prod-secret",
        invite_codes=["code1"],
        registration_codes=["prod-test-reg-code"],
        groq_api_key="gsk_fake_never_logged",
        database_url=db_url,
        log_transcripts_at_info=True,
    )
    app = create_app(cfg, llm_provider=GroqLLMRouter(cfg, client=mock_http))
    # Legacy /api/login is disabled in APP_ENV=prod; register via M32 account flow.
    client = TestClient(app)
    default_profile_id = client.get("/api/catalog").json()["default_profile_id"]
    reg = client.post(
        "/api/auth/register",
        json={
            "registration_code": "prod-test-reg-code",
            "username": "lukas.test",
            "password": "secure passphrase here",
            "password_confirm": "secure passphrase here",
            "display_name": "Lukas",
            "avatar_id": "avatar-01",
            "enrolled_profiles": [default_profile_id],
            "active_profile_id": default_profile_id,
            "accepted_terms_and_age": True,
            "timezone": "UTC",
        },
    )
    assert reg.status_code == 200

    with client.websocket_connect("/ws/exam") as ws:
        assert ws.receive_json()["part"] == "LOBBY"
        ws.send_json({"type": "start"})
        assert ws.receive_json()["part"] == "INTRO"
        assert ws.receive_json()["type"] == "bot"

        ws.send_json({"type": "user_text", "text": secret_phrase})
        assert ws.receive_json()["type"] == "user_final"
        assert ws.receive_json()["type"] == "state"
        assert ws.receive_json()["type"] == "bot"

        ws.send_json({"type": "end"})
        assert ws.receive_json()["part"] == "FINISHED"
        assert ws.receive_json()["type"] == "bot"
        assert ws.receive_json()["part"] == "REPORT"
        assert ws.receive_json()["type"] == "report"

    stderr = capsys.readouterr().err
    assert secret_phrase not in stderr
    assert "gsk_fake_never_logged" not in stderr
    assert "User turn (part=INTRO, chars=" in stderr


def test_oversized_audio_and_provider_outages_keep_exam_alive(tmp_path: Path) -> None:
    """STT outage, LLM 503 outage, oversized WAV, and Piper stub do not crash /ws/exam."""
    db_url = f"sqlite:///{(tmp_path / 'outage.db').as_posix()}"

    def outage_handler(_req: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    mock_http = httpx.AsyncClient(transport=httpx.MockTransport(outage_handler))
    cfg = Settings(
        app_env="test",
        secret_key="test-secret",
        invite_codes=["code1"],
        groq_api_key="gsk_fake",
        llm_models=["m1", "m2"],
        llm_fallback_reply="Entschuldigung, können Sie das bitte wiederholen?",
        database_url=db_url,
        ws_min_audio_bytes=100,
        ws_max_audio_bytes=5000,
    )
    app = create_app(
        cfg,
        llm_provider=GroqLLMRouter(cfg, client=mock_http),
        stt_provider=_FailingSTT(),
        tts_provider=PiperTTSProvider(
            Settings(
                app_env="test",
                database_url=db_url,
                piper_python="",
            )
        ),
    )
    client = _login(app)

    with client.websocket_connect("/ws/exam") as ws:
        assert ws.receive_json()["part"] == "LOBBY"
        ws.send_json({"type": "start"})
        assert ws.receive_json()["part"] == "INTRO"
        bot_intro = ws.receive_json()
        assert bot_intro["type"] == "bot"
        assert bot_intro["text"] == "Entschuldigung, können Sie das bitte wiederholen?"
        # Unconfigured Piper safely fell back to browser speech without crashing
        assert bot_intro["speak"] is True
        assert bot_intro["audio_url"] is None

        # Oversized WAV returns payload_too_large politely
        ws.send_bytes(b"RIFF" + b"\x00" * 6000)
        assert ws.receive_json()["code"] == "payload_too_large"

        # STT outage returns stt_error politely without dropping socket
        ws.send_bytes(build_test_wav(duration_seconds=0.1))
        assert ws.receive_json()["code"] == "stt_error"

        # User falls back to typed text while LLM is down -> still finishes with fallback report
        ws.send_json({"type": "user_text", "text": "Ich heiße Lukas."})
        assert ws.receive_json()["type"] == "user_final"
        assert ws.receive_json()["part"] == "TEIL1"
        assert ws.receive_json()["type"] == "bot"

        ws.send_json({"type": "end"})
        assert ws.receive_json()["part"] == "FINISHED"
        assert ws.receive_json()["type"] == "bot"
        assert ws.receive_json()["part"] == "REPORT"
        report_msg = ws.receive_json()
        assert report_msg["type"] == "report"
        assert report_msg["data"]["generated_by_model"] == "fallback"
        assert report_msg["data"]["pronunciation"]["text"] == "Not assessed in this version"
