"""Tests for Lesen scoring, Teil 4 edge cases, attempts API, autosave, and mistake bank."""

import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from app.attempts import score_lesen
from app.config import Settings
from app.content_bank import (
    LesenAd,
    LesenChoiceItem,
    LesenMatchItem,
    LesenSet,
    LesenTeil4,
    LesenTeilPassage,
    save_content_file,
)
from app.db import MistakeRow, create_db_engine
from app.main import create_app


def _make_full_lesen_set(set_id: str = "set1", *, status: str = "approved") -> LesenSet:
    teile = []
    for teil_num in (1, 2, 3):
        teile.append(
            LesenTeilPassage(
                teil=teil_num,
                title=f"Teil {teil_num}",
                text_type="newspaper" if teil_num == 1 else "notice" if teil_num == 2 else "email",
                body="Heute scheint die Sonne. Wir gehen spazieren.",
                items=[
                    LesenChoiceItem(
                        id=f"lesen_{set_id}_t{teil_num}_{i}",
                        set_id=set_id,
                        teil=teil_num,
                        prompt=f"Frage {i}?",
                        options={"a": "Ja", "b": "Nein", "c": "Vielleicht"},
                        answer_key="a",
                        rationale=f"Begruendung {teil_num}.{i}",
                        status=status,  # type: ignore[arg-type]
                    )
                    for i in range(1, 6)
                ],
            )
        )
    teile.append(
        LesenTeil4(
            title="Anzeigen",
            ads=[
                LesenAd(label=lbl, title=f"Ad {lbl}", body="Kurztext.")
                for lbl in ("a", "b", "c", "d", "e", "f")
            ],
            items=[
                LesenMatchItem(
                    id=f"lesen_{set_id}_t4_{i}",
                    set_id=set_id,
                    person_name=f"Person {i}",
                    situation="Sucht etwas.",
                    answer_key=key,  # type: ignore[arg-type]
                    rationale=f"Begruendung 4.{i}",
                    status=status,  # type: ignore[arg-type]
                )
                for i, key in enumerate(("a", "b", "c", "d", "X"), start=1)
            ],
        )
    )
    return LesenSet(set_id=set_id, teile=teile)


def test_alembic_0002_adds_attempts_and_mistakes_without_audio_columns(
    tmp_path: Path,
) -> None:
    """Migration 0002 creates attempts and mistakes tables with zero audio columns."""
    db_file = tmp_path / "m10.db"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(cfg, "head")

    inspector = inspect(create_db_engine(f"sqlite:///{db_file.as_posix()}"))
    tables = set(inspector.get_table_names())
    assert {"sessions", "turns", "reports", "attempts", "mistakes"}.issubset(tables)
    for tbl in ("attempts", "mistakes"):
        cols = {c["name"] for c in inspector.get_columns(tbl)}
        assert not any("audio" in col or "wav" in col for col in cols)


def test_score_lesen_handles_full_score_x_unanswered_and_double_used_ads() -> None:
    """Scoring awards 1 pt/item * 1.25, supports X, and zeros unanswered or reused Teil 4 ads."""
    lesen_set = _make_full_lesen_set()

    # Perfect 20/20 (with lowercase 'x' normalized to 'X')
    perfect_answers = {
        f"lesen_set1_t{t}_{i}": "a" for t in (1, 2, 3) for i in range(1, 6)
    }
    perfect_answers.update(
        {
            "lesen_set1_t4_1": "a",
            "lesen_set1_t4_2": "b",
            "lesen_set1_t4_3": "c",
            "lesen_set1_t4_4": "d",
            "lesen_set1_t4_5": "x",
        }
    )
    res_perfect = score_lesen(lesen_set, perfect_answers, scale_factor=1.25)
    assert res_perfect["raw_score"] == 20.0
    assert res_perfect["scaled_score"] == 25.0

    # Double-used ad 'b' on t4_1 and t4_2 + unanswered t4_3 + multiple 'X' on t4_4 & t4_5
    edge_answers = dict(perfect_answers)
    edge_answers["lesen_set1_t4_1"] = "b"
    edge_answers["lesen_set1_t4_2"] = "b"
    edge_answers["lesen_set1_t4_3"] = ""
    edge_answers["lesen_set1_t4_4"] = "X"
    edge_answers["lesen_set1_t4_5"] = "X"

    res_edge = score_lesen(lesen_set, edge_answers, scale_factor=1.25)
    by_id = {item["item_id"]: item for item in res_edge["items"]}
    # Both t4_1 and t4_2 lose points due to double-used ad 'b'
    assert by_id["lesen_set1_t4_1"]["correct"] is False
    assert by_id["lesen_set1_t4_1"]["flag"] == "double_used_ad"
    assert by_id["lesen_set1_t4_2"]["correct"] is False
    assert by_id["lesen_set1_t4_2"]["flag"] == "double_used_ad"
    assert by_id["lesen_set1_t4_3"]["flag"] == "unanswered"
    # 'X' can be used freely without triggering double_used_ad
    assert by_id["lesen_set1_t4_5"]["correct"] is True
    assert res_edge["raw_score"] == 16.0
    assert res_edge["scaled_score"] == 20.0


def test_lesen_attempts_lifecycle_practice_exam_resume_and_mistakes(
    tmp_path: Path,
) -> None:
    """Test /api/attempts start, autosave, resume, practice vs exam submit, and mistake recording."""
    content_dir = tmp_path / "content"
    save_content_file(
        content_dir / "lesen" / "set1.json",
        _make_full_lesen_set("set1", status="approved"),
    )
    db_url = f"sqlite:///{(tmp_path / 'lesen_api.db').as_posix()}"
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            database_url=db_url,
            content_dir=str(content_dir),
            allow_unapproved_content=False,
        )
    )
    client = TestClient(app)

    assert (
        client.post("/api/attempts", json={"module": "lesen", "mode": "practice"}).status_code
        == 401
    )
    client.post("/api/login", json={"invite_code": "code1", "display_name": "Anna"})

    # Practice mode start -> no keys leaked
    start_res = client.post(
        "/api/attempts",
        json={"module": "lesen", "set_id": "set1", "mode": "practice"},
    )
    assert start_res.status_code == 200
    start_data = start_res.json()
    assert start_data["timer_minutes"] is None
    assert "answer_key" not in json.dumps(start_data["payload"])
    attempt_id = start_data["attempt_id"]

    # Autosave & resume
    save_res = client.post(
        f"/api/attempts/{attempt_id}/answers",
        json={"answers": {"lesen_set1_t1_1": "a", "lesen_set1_t1_2": "b"}},
    )
    assert save_res.status_code == 200
    assert save_res.json()["saved_count"] == 2

    resume_res = client.get(f"/api/attempts/{attempt_id}")
    assert resume_res.status_code == 200
    assert resume_res.json()["answers"]["lesen_set1_t1_1"] == "a"

    # Submit practice -> returns per-item rationales + records mistakes
    submit_res = client.post(f"/api/attempts/{attempt_id}/submit", json={})
    assert submit_res.status_code == 200
    sub_data = submit_res.json()
    assert sub_data["raw_score"] == 1.0
    assert sub_data["scaled_score"] == 1.25
    assert sub_data["feedback_hidden"] is False
    assert len(sub_data["items"]) == 20
    assert sub_data["items"][1]["correct_answer"] == "a"
    assert sub_data["items"][1]["rationale"]

    # 19 failed/unanswered items inserted into mistakes table
    with app.state.db_session_factory() as db:
        mistakes = db.execute(
            select(MistakeRow).where(MistakeRow.user_display_name == "Anna")
        ).scalars().all()
        assert len(mistakes) == 19

    # Exam mode -> timer set, submit hides rationales/items
    exam_start = client.post(
        "/api/attempts",
        json={"module": "lesen", "set_id": "set1", "mode": "exam"},
    )
    assert exam_start.status_code == 200
    exam_data = exam_start.json()
    assert exam_data["timer_minutes"] == 30
    exam_id = exam_data["attempt_id"]

    exam_submit = client.post(
        f"/api/attempts/{exam_id}/submit",
        json={"answers": {"lesen_set1_t1_1": "a"}},
    )
    assert exam_submit.status_code == 200
    exam_res = exam_submit.json()
    assert exam_res["raw_score"] == 1.0
    assert exam_res["feedback_hidden"] is True
    assert exam_res["items"] == []

    # Another user cannot read Anna's attempt
    client2 = TestClient(app)
    client2.post("/api/login", json={"invite_code": "code1", "display_name": "Bob"})
    assert client2.get(f"/api/attempts/{attempt_id}").status_code == 404
