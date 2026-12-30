"""Tests for M36 content status gating and owner-only simulation approval."""

import json
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import Settings
from app.db import UserRow
from app.main import create_app


def _write_sample_scenario(sim_dir: Path, scenario_id: str, status: str) -> None:
    payload = {
        "id": scenario_id,
        "title": f"Scenario {scenario_id}",
        "category": "Daily life",
        "setting": "A sample English setting.",
        "persona": {
            "role": "Clerk (formal)",
            "register": "Sie",
            "names_female": ["Anna"],
            "names_male": ["Max"],
            "names_neutral": ["Alex"],
        },
        "learner_role": "Visitor",
        "goals": [
            {"id": "g1", "label": "Greet politely", "hint_keywords": ["hallo"]},
            {"id": "g2", "label": "Ask a question", "hint_keywords": ["wie"]},
            {"id": "g3", "label": "Say goodbye", "hint_keywords": ["tschüss"]},
        ],
        "opening_line": "Guten Tag!",
        "max_learner_turns": 8,
        "hint_phrases": [
            "Hallo — Hello",
            "Wie geht es Ihnen? — How are you?",
            "Bitte — Please",
            "Danke — Thank you",
            "Auf Wiedersehen — Goodbye",
        ],
        "estimated_minutes": 4,
        "difficulty": "A2",
        "status": status,
    }
    (sim_dir / f"{scenario_id}.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )


def _register(client: TestClient, username: str) -> None:
    default_pid = client.get("/api/catalog").json()["default_profile_id"]
    res = client.post(
        "/api/auth/register",
        json={
            "registration_code": "reg-owner-test",
            "username": username,
            "password": "secure test passphrase",
            "password_confirm": "secure test passphrase",
            "display_name": username,
            "avatar_id": "avatar-01",
            "enrolled_profiles": [default_pid],
            "active_profile_id": default_pid,
            "accepted_terms_and_age": True,
            "timezone": "UTC",
        },
    )
    assert res.status_code == 200


def test_draft_scenarios_hidden_from_non_owners_and_approved_by_owner(
    tmp_path: Path,
) -> None:
    sim_dir = tmp_path / "sims"
    sim_dir.mkdir(parents=True)
    _write_sample_scenario(sim_dir, "draft_one", "draft")
    _write_sample_scenario(sim_dir, "approved_one", "approved")

    cfg = Settings(
        app_env="test",
        fake_providers=True,
        allow_unapproved_content=False,
        database_url=f"sqlite:///{(tmp_path / 'review.db').as_posix()}",
        registration_codes="reg-owner-test",
        secret_key="review-test-secret",
    )
    app = create_app(cfg)
    default_prof = app.state.default_profile

    with patch.object(
        type(default_prof), "resolve_simulations_dir", return_value=sim_dir
    ):
        user_client = TestClient(app)
        _register(user_client, "regularuser")

        # Non-owner sees ONLY approved_one; draft_one is hidden and forbidden.
        list_user = user_client.get("/api/simulations")
        assert list_user.status_code == 200
        assert list_user.json()["is_owner"] is False
        assert [s["id"] for s in list_user.json()["scenarios"]] == ["approved_one"]
        assert user_client.get("/api/simulations/draft_one").status_code == 403
        assert (
            user_client.post("/api/owner/simulations/draft_one/approve").status_code
            == 403
        )

        # Owner sees both draft_one and approved_one and can approve draft_one.
        owner_client = TestClient(app)
        _register(owner_client, "siteowner")
        with app.state.db_session_factory() as db:
            row = db.execute(
                select(UserRow).where(UserRow.username_lower == "siteowner")
            ).scalar_one()
            row.role = "owner"
            db.commit()

        list_owner = owner_client.get("/api/simulations")
        assert list_owner.status_code == 200
        assert list_owner.json()["is_owner"] is True
        assert {s["id"] for s in list_owner.json()["scenarios"]} == {
            "approved_one",
            "draft_one",
        }

        approved = owner_client.post("/api/owner/simulations/draft_one/approve")
        assert approved.status_code == 200
        body = approved.json()
        assert body["status"] == "approved"
        assert body["approved_by"] == "siteowner"
        assert str(body["approved_at"]).endswith("Z")

        # Now regular user sees both.
        after = user_client.get("/api/simulations").json()["scenarios"]
        assert {s["id"] for s in after} == {"approved_one", "draft_one"}
