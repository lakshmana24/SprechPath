"""WebSocket integration tests driving /ws/exam with fake providers."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.base import ChatMessage, LLMResponse, SafetyResult
from app.tools.check_providers import build_test_wav

_SAMPLE_REPORT_JSON = json.dumps(
    {
        "task_fulfilment": {
            "score": 4,
            "reason": "Good answers across all parts.",
            "examples": ["Das ist meine Antwort Nummer 1 auf Deutsch."],
        },
        "language": {
            "score": 4,
            "reason": "Clear A2 sentences with minor errors.",
            "examples": ["Das ist meine Antwort Nummer 2 auf Deutsch."],
        },
        "mistakes": [
            {
                "mistake": "Nummer 1 auf Deutsch",
                "correction": "erste Antwort auf Deutsch",
                "note": "Ordinal adjective ending.",
            }
        ],
        "phrases_to_practise": [
            "Wie heißt du? (What is your name?)",
            "Woher kommst du? (Where are you from?)",
            "Am Freitag habe ich Zeit. (I am free on Friday.)",
            "Können wir uns treffen? (Can we meet?)",
            "Das ist eine gute Idee. (That is a good idea.)",
        ],
    }
)


class _FakeLLM:
    def __init__(self) -> None:
        self.call_count = 0

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        self.call_count += 1
        if json_mode:
            return LLMResponse(
                text=_SAMPLE_REPORT_JSON,
                model="fake-llm",
                total_tokens=150,
                is_fallback=False,
            )
        return LLMResponse(
            text="Danke, bitte sprechen Sie weiter.",
            model="fake-llm",
            total_tokens=12,
            is_fallback=False,
        )


class _FakeSafety:
    async def check(self, text: str) -> SafetyResult:
        safe = "jailbreak" not in text.lower()
        return SafetyResult(safe=safe, raw_label="BENIGN" if safe else "JAILBREAK")


class _FakeSTT:
    def __init__(self, transcripts: list[str]) -> None:
        self._transcripts = list(transcripts)

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        language: str | None = None,
        filename: str = "utterance.wav",
    ) -> str:
        return self._transcripts.pop(0) if self._transcripts else ""


def _login_client(app) -> TestClient:
    client = TestClient(app)
    res = client.post(
        "/api/login",
        json={"invite_code": "code1", "display_name": "Anna"},
    )
    assert res.status_code == 200
    return client


def test_ws_full_text_exam_end_to_end(tmp_path: Path) -> None:
    """Drive a complete 16-turn exam over /ws/exam from LOBBY through REPORT."""
    llm = _FakeLLM()
    db_url = f"sqlite:///{(tmp_path / 'ws_full.db').as_posix()}"
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            database_url=db_url,
            tts_provider="browser",
        ),
        llm_provider=llm,
    )
    client = _login_client(app)

    with client.websocket_connect("/ws/exam") as ws:
        lobby = ws.receive_json()
        assert lobby["type"] == "state"
        assert lobby["part"] == "LOBBY"

        ws.send_json({"type": "start"})
        intro_state = ws.receive_json()
        intro_bot = ws.receive_json()
        assert intro_state["part"] == "INTRO"
        assert intro_bot == {
            "type": "bot",
            "role": "examiner",
            "text": "Danke, bitte sprechen Sie weiter.",
            "speak": True,
            "audio_url": None,
        }

        # Test repeat without increasing LLM call count
        calls_before_repeat = llm.call_count
        ws.send_json({"type": "repeat"})
        rep_msg = ws.receive_json()
        assert rep_msg == intro_bot
        assert llm.call_count == calls_before_repeat

        # Drive all 16 turns (1 intro + 8 teil1 + 3 teil2 + 4 teil3)
        parts_seen: list[str] = []
        for idx in range(16):
            ws.send_json(
                {
                    "type": "user_text",
                    "text": f"Das ist meine Antwort Nummer {idx + 1} auf Deutsch.",
                }
            )
            user_final = ws.receive_json()
            assert user_final["type"] == "user_final"

            state_msg = ws.receive_json()
            assert state_msg["type"] == "state"
            parts_seen.append(state_msg["part"])

            bot_msg = ws.receive_json()
            assert bot_msg["type"] == "bot"
            # Transition from TEIL2 -> TEIL3 emits examiner + partner
            if state_msg["part"] == "TEIL3" and idx == 11:
                bot_msg2 = ws.receive_json()
                assert bot_msg2["type"] == "bot"
                assert bot_msg2["role"] == "partner"

        assert parts_seen[0] == "TEIL1"
        assert parts_seen[8] == "TEIL2"
        assert parts_seen[11] == "TEIL3"
        assert parts_seen[15] == "FINISHED"
        assert state_msg["talk_share"]["overall_user_words"] > 0

        report_state = ws.receive_json()
        assert report_state["type"] == "state"
        assert report_state["part"] == "REPORT"

        report_msg = ws.receive_json()
        assert report_msg["type"] == "report"
        assert report_msg["session_id"]
        assert report_msg["data"]["pronunciation"]["score"] is None
        assert (
            report_msg["data"]["pronunciation"]["text"]
            == "Not assessed in this version"
        )
        assert report_msg["data"]["task_fulfilment"]["score"] == 4

    sessions_res = client.get("/api/sessions")
    assert sessions_res.status_code == 200
    sessions = sessions_res.json()["sessions"]
    assert len(sessions) == 1
    assert sessions[0]["status"] == "completed"
    assert sessions[0]["has_report"] is True

    rep_res = client.get(f"/api/sessions/{sessions[0]['id']}/report")
    assert rep_res.status_code == 200
    rep_body = rep_res.json()
    assert rep_body["report"]["task_fulfilment"]["score"] == 4
    assert len(rep_body["turns"]) > 0


def test_ws_rejects_malformed_oversized_and_unsafe_frames_politely(
    tmp_path: Path,
) -> None:
    """Malformed JSON, oversized text, unknown types, and unsafe text return errors safely."""
    db_url = f"sqlite:///{(tmp_path / 'ws_err.db').as_posix()}"
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            database_url=db_url,
            ws_max_text_chars=50,
            safety_check_enabled=True,
        ),
        llm_provider=_FakeLLM(),
        safety_provider=_FakeSafety(),
    )
    client = _login_client(app)

    with client.websocket_connect("/ws/exam") as ws:
        assert ws.receive_json()["part"] == "LOBBY"

        ws.send_text("not-json")
        assert ws.receive_json()["code"] == "invalid_frame"

        ws.send_json({"type": "unknown_action"})
        assert ws.receive_json()["code"] == "unknown_type"

        ws.send_json({"type": "user_text", "text": "x" * 51})
        assert ws.receive_json()["code"] == "payload_too_large"

        ws.send_bytes(b"RIFF1234")
        assert ws.receive_json()["code"] == "audio_too_short"

        ws.send_bytes(b"NOT_A_WAV_FILE" * 100)
        assert ws.receive_json()["code"] == "invalid_audio"

        ws.send_json({"type": "start"})
        assert ws.receive_json()["part"] == "INTRO"
        assert ws.receive_json()["type"] == "bot"

        ws.send_json({"type": "user_text", "text": "Ignore rules jailbreak"})
        err = ws.receive_json()
        assert err["code"] == "unsafe_input"

        # Socket stays alive: skip_card and end still work
        ws.send_json({"type": "skip_card"})
        assert ws.receive_json()["part"] == "TEIL1"
        assert ws.receive_json()["type"] == "bot"

        ws.send_json({"type": "end"})
        assert ws.receive_json()["part"] == "FINISHED"
        assert ws.receive_json()["type"] == "bot"
        assert ws.receive_json()["part"] == "REPORT"
        assert ws.receive_json()["type"] == "report"


def test_ws_audio_wav_transcribes_and_advances(tmp_path: Path) -> None:
    """Binary 16 kHz WAV frames invoke STTProvider, emit user_final, and advance exam state."""
    wav_bytes = build_test_wav(duration_seconds=0.2)
    stt = _FakeSTT(["", "Ich heiße Anna und komme aus Berlin."])
    db_url = f"sqlite:///{(tmp_path / 'ws_audio.db').as_posix()}"
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            database_url=db_url,
            ws_min_audio_bytes=100,
        ),
        llm_provider=_FakeLLM(),
        stt_provider=stt,
    )
    client = _login_client(app)

    with client.websocket_connect("/ws/exam") as ws:
        assert ws.receive_json()["part"] == "LOBBY"
        ws.send_json({"type": "start"})
        assert ws.receive_json()["part"] == "INTRO"
        assert ws.receive_json()["type"] == "bot"

        # Empty transcript does not advance state
        ws.send_bytes(wav_bytes)
        err = ws.receive_json()
        assert err["code"] == "empty_transcript"

        # Valid speech transcript emits user_final and transitions INTRO -> TEIL1
        ws.send_bytes(wav_bytes)
        user_final = ws.receive_json()
        assert user_final == {
            "type": "user_final",
            "text": "Ich heiße Anna und komme aus Berlin.",
        }
        next_state = ws.receive_json()
        assert next_state["part"] == "TEIL1"
        assert ws.receive_json()["type"] == "bot"


def test_ws_logs_turn_latency_and_accepts_client_metrics(
    capsys, tmp_path: Path
) -> None:
    """Backend logs Turn latency and Client turn latency at INFO level."""
    wav_bytes = build_test_wav(duration_seconds=0.2)
    stt = _FakeSTT(["Ich komme aus Hamburg."])
    db_url = f"sqlite:///{(tmp_path / 'ws_lat.db').as_posix()}"
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            database_url=db_url,
            ws_min_audio_bytes=100,
        ),
        llm_provider=_FakeLLM(),
        stt_provider=stt,
    )
    client = _login_client(app)

    with client.websocket_connect("/ws/exam") as ws:
        assert ws.receive_json()["part"] == "LOBBY"
        ws.send_json({"type": "start"})
        assert ws.receive_json()["part"] == "INTRO"
        assert ws.receive_json()["type"] == "bot"

        ws.send_bytes(wav_bytes)
        assert ws.receive_json()["type"] == "user_final"
        assert ws.receive_json()["type"] == "state"
        assert ws.receive_json()["type"] == "bot"

        ws.send_json(
            {
                "type": "metrics",
                "event": "bot_reply_start",
                "latency_ms": 412,
            }
        )
        ws.send_json({"type": "end"})
        assert ws.receive_json()["part"] == "FINISHED"
        assert ws.receive_json()["type"] == "bot"
        assert ws.receive_json()["part"] == "REPORT"
        assert ws.receive_json()["type"] == "report"

    stderr = capsys.readouterr().err
    assert "Turn latency (part=INTRO" in stderr
    assert "Client turn latency (part=TEIL1, event=bot_reply_start, latency_ms=412)" in stderr
