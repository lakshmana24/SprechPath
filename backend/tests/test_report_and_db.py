"""Tests for Alembic initial migration, DB models (no audio columns), report schema, and history API."""

import json
import random
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect

from app.config import Settings
from app.db import (
    create_db_engine,
    create_exam_session,
    create_session_factory,
    resolve_database_url,
    save_report_and_finish_session,
)
from app.exam import ExamPart, ExamSession, load_card_bank, pick_session_cards
from app.main import create_app
from app.providers.base import ChatMessage, LLMResponse
from app.report import (
    PRACTICE_DISCLAIMER,
    PRONUNCIATION_NOT_ASSESSED,
    generate_report,
)


class _SequencedLLM:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls = 0

    async def generate(
        self,
        messages: list[ChatMessage],
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        json_mode: bool = False,
        raise_on_failure: bool = False,
    ) -> LLMResponse:
        self.calls += 1
        text = self._responses.pop(0) if self._responses else "{}"
        return LLMResponse(
            text=text, model="mock-report-model", total_tokens=100, is_fallback=False
        )


def test_alembic_upgrade_creates_schema_with_no_audio_columns(tmp_path: Path) -> None:
    """Alembic 0001_initial creates sessions, turns, reports with zero audio columns."""
    db_file = tmp_path / "alembic_test.db"
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "head")

    engine = create_db_engine(f"sqlite:///{db_file.as_posix()}")
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {"sessions", "turns", "reports"}.issubset(tables)

    for table in ("sessions", "turns", "reports"):
        col_names = {col["name"] for col in inspector.get_columns(table)}
        assert not any("audio" in name or "wav" in name for name in col_names)


async def test_generate_report_retries_once_on_invalid_json() -> None:
    """Invalid JSON on attempt 1 retries once and parses valid JSON on attempt 2."""
    valid_json = json.dumps(
        {
            "task_fulfilment": {
                "score": 5,
                "reason": "Answered every question clearly.",
                "examples": ["Ich komme aus Berlin."],
            },
            "language": {
                "score": 4,
                "reason": "Good A2 grammar.",
                "examples": ["Am Freitag habe ich Zeit."],
            },
            "mistakes": [
                {
                    "mistake": "ich bin gehen",
                    "correction": "ich bin gegangen",
                    "note": "Use past participle for Perfekt.",
                }
            ],
            "phrases_to_practise": [
                "Ich komme aus ... (I am from ...)",
                "Mein Hobby ist ... (My hobby is ...)",
                "Wann hast du Zeit? (When are you free?)",
                "Das passt mir gut. (That suits me well.)",
                "Können Sie das wiederholen? (Can you repeat that?)",
            ],
        }
    )

    llm = _SequencedLLM(["not valid json", f"```json\n{valid_json}\n```"])
    cfg = Settings(app_env="test", min_user_talk_share=0.4)
    cards = pick_session_cards(load_card_bank(cfg.card_bank_path), rng=random.Random(1))
    session = ExamSession(display_name="Anna", settings=cfg, llm=llm, cards=cards)
    session.talk_share.record_bot(ExamPart.INTRO, "Guten Tag, bitte stellen Sie sich vor.")
    session.talk_share.record_user(ExamPart.INTRO, "Hallo.")

    report = await generate_report(
        session=session,
        turns=[("INTRO", "examiner", "Guten Tag."), ("INTRO", "user", "Hallo.")],
        llm=llm,
        settings=cfg,
    )

    assert llm.calls == 2
    assert report.disclaimer == PRACTICE_DISCLAIMER
    assert report.task_fulfilment.score == 5
    assert report.pronunciation.score is None
    assert report.pronunciation.text == PRONUNCIATION_NOT_ASSESSED
    assert report.low_talk_share_flagged is True
    assert report.low_talk_share_note is not None
    assert len(report.phrases_to_practise) == 5


async def test_generate_report_falls_back_gracefully_after_two_bad_json_replies() -> None:
    """If both LLM attempts return invalid JSON, generate_report returns a safe fallback."""
    llm = _SequencedLLM(["{broken", "{still broken"])
    cfg = Settings(app_env="test")
    cards = pick_session_cards(load_card_bank(cfg.card_bank_path), rng=random.Random(1))
    session = ExamSession(display_name="Anna", settings=cfg, llm=llm, cards=cards)

    report = await generate_report(
        session=session,
        turns=[("INTRO", "user", "Hallo, ich bin Anna.")],
        llm=llm,
        settings=cfg,
    )

    assert llm.calls == 2
    assert report.generated_by_model == "fallback"
    assert report.task_fulfilment.score is None
    assert report.pronunciation.score is None
    assert len(report.phrases_to_practise) == 5


def test_sessions_and_report_rest_endpoints_are_user_scoped(tmp_path: Path) -> None:
    """GET /api/sessions and /api/sessions/{id}/report enforce auth and display_name ownership."""
    db_url = f"sqlite:///{(tmp_path / 'rest_history.db').as_posix()}"
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            database_url=db_url,
        )
    )
    db_factory = app.state.db_session_factory

    anna_sid = create_exam_session(db_factory, display_name="Anna")
    save_report_and_finish_session(
        db_factory,
        session_id=anna_sid,
        report_json=json.dumps({"disclaimer": PRACTICE_DISCLAIMER}),
    )
    bob_sid = create_exam_session(db_factory, display_name="Bob")
    save_report_and_finish_session(
        db_factory,
        session_id=bob_sid,
        report_json=json.dumps({"disclaimer": PRACTICE_DISCLAIMER}),
    )

    client = TestClient(app)
    assert client.get("/api/sessions").status_code == 401

    client.post("/api/login", json={"invite_code": "code1", "display_name": "Anna"})

    res = client.get("/api/sessions")
    assert res.status_code == 200
    ids = [item["id"] for item in res.json()["sessions"]]
    assert ids == [anna_sid]

    own_report = client.get(f"/api/sessions/{anna_sid}/report")
    assert own_report.status_code == 200
    assert own_report.json()["report"]["disclaimer"] == PRACTICE_DISCLAIMER

    other_report = client.get(f"/api/sessions/{bob_sid}/report")
    assert other_report.status_code == 404



def test_filter_spoken_mistakes_drops_stt_punctuation_and_spacing_artifacts() -> None:
    """Spoken mistake filter strips comma/spacing-only items and keeps real grammar issues."""
    from app.report import MistakeItem, filter_spoken_mistakes

    items = [
        MistakeItem(
            mistake="Guten Tag Frau Weber.",
            correction="Guten Tag, Frau Weber.",
            note="Use a comma to separate the greeting.",
        ),
        MistakeItem(
            mistake="Gutentag",
            correction="Guten Tag",
            note="Spelling and spacing.",
        ),
        MistakeItem(
            mistake="ich bin gehen",
            correction="ich bin gegangen",
            note="Use Perfekt participle.",
        ),
    ]
    filtered = filter_spoken_mistakes(items)
    assert len(filtered) == 1
    assert filtered[0].mistake == "ich bin gehen"


def test_overview_endpoint_returns_user_scoped_counts(tmp_path: Path) -> None:
    """GET /api/overview requires authentication and scopes counts to current user."""
    cfg = Settings(
        app_env="test",
        secret_key="overview-secret",
        invite_codes=["code1"],
        database_url=f"sqlite:///{(tmp_path / 'overview.db').as_posix()}",
    )
    app = create_app(cfg)
    client = TestClient(app)

    assert client.get("/api/overview").status_code == 401

    assert (
        client.post(
            "/api/login", json={"invite_code": "code1", "display_name": "Nina"}
        ).status_code
        == 200
    )
    sid = create_exam_session(app.state.db_session_factory, display_name="Nina")
    save_report_and_finish_session(
        app.state.db_session_factory,
        session_id=sid,
        report_json="{}",
        status="completed",
    )

    resp = client.get("/api/overview")
    assert resp.status_code == 200
    data = resp.json()
    assert data["completed_counts"]["sprechen"] == 1
    assert data["unreviewed_mistakes"] == 0


def test_resolve_database_url_legacy_fallback(tmp_path: Path, caplog) -> None:
    """Falls back to sprechpath.db with a warning when rumzhi.db does not exist yet."""
    legacy_db = tmp_path / "sprechpath.db"
    legacy_db.write_bytes(b"")

    resolved = resolve_database_url(
        "sqlite:///./rumzhi.db", backend_root=tmp_path
    )
    assert resolved == f"sqlite:///{legacy_db.resolve().as_posix()}"
    assert "falling back to existing 'sprechpath.db'" in caplog.text

    new_db = tmp_path / "rumzhi.db"
    new_db.write_bytes(b"")
    resolved_new = resolve_database_url(
        "sqlite:///./rumzhi.db", backend_root=tmp_path
    )
    assert resolved_new == f"sqlite:///{new_db.resolve().as_posix()}"
