"""Tests for GET /api/history unified timeline endpoint."""

from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.db import AttemptRow, ExamSessionRow, MockExamRow, ReportRow, utc_now
from app.main import create_app


def test_unified_history_merges_filters_and_isolates_users(tmp_path: Path) -> None:
    """GET /api/history merges attempts, sessions, mocks; filters by kind/days/user/profile."""
    cfg = Settings(
        app_env="test",
        fake_providers=True,
        allow_unapproved_content=True,
        database_url=f"sqlite:///{(tmp_path / 'hist.db').as_posix()}",
        voices_dir=str(tmp_path / "no_voices"),
        audio_cache_dir=str(tmp_path / "cache"),
        invite_codes="c1",
        secret_key="test-secret",
    )
    app = create_app(cfg)
    now = utc_now()

    with app.state.db_session_factory() as db:
        # Recent Lesen attempt
        db.add(
            AttemptRow(
                id="att-1",
                profile_id="de-goethe-a2",
                user_display_name="Alice",
                module="lesen",
                set_id="set1",
                mode="exam",
                started_at=now - timedelta(hours=2),
                finished_at=now - timedelta(hours=1),
                raw_score=16.0,
                scaled_score=20.0,
                answers_json="{}",
                status="submitted",
            )
        )
        # Old Sprechen session (45 days ago)
        db.add(
            ExamSessionRow(
                id="sess-old",
                profile_id="de-goethe-a2",
                display_name="Alice",
                started_at=now - timedelta(days=45),
                ended_at=now - timedelta(days=45),
                status="completed",
            )
        )
        db.add(
            ReportRow(
                session_id="sess-old",
                json="{}",
                created_at=now - timedelta(days=45),
            )
        )
        # Recent Mock exam
        db.add(
            MockExamRow(
                id="mock-1",
                profile_id="de-goethe-a2",
                user_display_name="Alice",
                started_at=now - timedelta(minutes=30),
                finished_at=now - timedelta(minutes=5),
                total_score=72.5,
                passed=True,
            )
        )
        # Another user's record (must NOT leak)
        db.add(
            AttemptRow(
                id="att-other",
                profile_id="de-goethe-a2",
                user_display_name="Bob",
                module="hoeren",
                set_id="set1",
                mode="practice",
                started_at=now,
                finished_at=now,
                raw_score=10.0,
                scaled_score=12.5,
                answers_json="{}",
                status="submitted",
            )
        )
        db.commit()

    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "c1", "display_name": "Alice"}
        ).status_code == 200

        all_res = client.get("/api/history?profile=de-goethe-a2")
        assert all_res.status_code == 200
        items = all_res.json()["items"]
        assert [it["id"] for it in items] == ["mock-1", "att-1", "sess-old"]
        assert items[0]["link"] == "/mock/mock-1"
        assert items[1]["link"] == "/lesen/att-1"
        assert items[2]["link"] == "/report/sess-old"

        # Filter by kind=mock
        mock_res = client.get("/api/history?profile=de-goethe-a2&kind=mock")
        assert mock_res.status_code == 200
        assert [it["id"] for it in mock_res.json()["items"]] == ["mock-1"]

        # Filter by days=7 excludes 45-day-old session
        recent_res = client.get("/api/history?profile=de-goethe-a2&days=7")
        assert recent_res.status_code == 200
        assert [it["id"] for it in recent_res.json()["items"]] == ["mock-1", "att-1"]
