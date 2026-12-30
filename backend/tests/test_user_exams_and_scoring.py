"""Tests for M31 single-source profiles, scoring interface, and user_exams API."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.config import Settings
from app.main import create_app
from app.profiles import (
    DefaultProfileScorer,
    get_profile_scorer,
    load_profile,
    register_profile_scorer,
)
from app.profiles.scoring import _SCORER_REGISTRY


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        app_env="test",
        fake_providers=True,
        allow_unapproved_content=True,
        database_url=f"sqlite:///{(tmp_path / 'm31.db').as_posix()}",
        voices_dir=str(tmp_path / "no_voices"),
        audio_cache_dir=str(tmp_path / "cache"),
        invite_codes="c1",
        secret_key="test-secret",
    )


def test_catalog_exposes_provider_disclaimer_modules_and_mock_structure(
    tmp_path: Path,
) -> None:
    """GET /api/catalog returns full single-source profile details for the UI."""
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "c1", "display_name": "Nora"}
        ).status_code == 200
        res = client.get("/api/catalog")
        assert res.status_code == 200
        prof = res.json()["profiles"]["de-goethe-a2"]
        assert prof["provider_name"] == "Goethe-Institut"
        assert "Goethe-Institut" in prof["disclaimer_text"]
        assert prof["mock_exam"]["module_order"] == [
            "lesen",
            "hoeren",
            "schreiben",
            "sprechen",
        ]
        assert prof["modules"]["lesen"]["display_name"] == "Lesen"
        assert prof["modules"]["lesen"]["native_term"] == "Lesen"
        assert prof["modules"]["lesen"]["type"] == "reading"
        assert prof["modules"]["lesen"]["description"]
        assert "practice" in prof["modules"]["lesen"]["allowed_modes"]


def test_profile_scorer_interface_and_custom_override(tmp_path: Path) -> None:
    """DefaultProfileScorer drives scaling/pass rules and allows per-profile overrides."""
    cfg = _make_settings(tmp_path)
    profile = load_profile("de-goethe-a2", cfg)
    scorer = get_profile_scorer(profile, cfg)

    assert scorer.scale_raw_score(16, max_raw=20, max_scaled=25) == 20.0
    assert scorer.scale_raw_score(25, max_raw=20, max_scaled=25) == 25.0

    default_oral = scorer.map_oral_report(
        {"task_fulfilment": {"score": 4}, "language": {"score": 4}}
    )
    assert default_oral["scaled_score"] == 20.0
    conservative_oral = scorer.map_oral_report(
        {"task_fulfilment": {"score": 5}, "language": {"score": 5}},
        formula_override="conservative",
    )
    assert conservative_oral["scaled_score"] == 20.0

    pass_check = scorer.evaluate_pass(written_total=45.0, oral_total=15.0)
    assert pass_check["passed"] is True
    fail_oral = scorer.evaluate_pass(written_total=60.0, oral_total=10.0)
    assert fail_oral["passed"] is False

    class _CustomScorer(DefaultProfileScorer):
        def scale_raw_score(
            self,
            raw_score: float,
            *,
            max_raw: float | None = None,
            max_scaled: float | None = None,
        ) -> float:
            _ = (max_raw, max_scaled)
            return float(raw_score) * 2.0

    key = "test-custom-scorer"
    try:
        register_profile_scorer(key, _CustomScorer)
        dummy = profile.model_copy(update={"id": key})
        assert get_profile_scorer(dummy).scale_raw_score(7.5) == 15.0
    finally:
        _SCORER_REGISTRY.pop(key, None)


def test_user_exams_api_and_coming_soon_rejection(tmp_path: Path) -> None:
    """User auto-enrols in default profile, cannot enrol in coming-soon, and cannot drop last exam."""
    app = create_app(_make_settings(tmp_path))
    with TestClient(app) as client:
        assert client.post(
            "/api/login", json={"invite_code": "c1", "display_name": "Sam"}
        ).status_code == 200

        listing = client.get("/api/user/exams")
        assert listing.status_code == 200
        body = listing.json()
        assert body["active_profile_id"] == "de-goethe-a2"
        assert len(body["exams"]) == 1
        assert body["exams"][0]["is_active"] is True

        # Unavailable / coming-soon profile rejected
        bad = client.post(
            "/api/user/exams",
            json={"profile_id": "de-goethe-b1", "set_active": True},
        )
        assert bad.status_code in (400, 404)

        # Cannot remove the last enrolled exam
        drop_last = client.delete("/api/user/exams/de-goethe-a2")
        assert drop_last.status_code == 400


def test_alembic_0010_user_exams_upgrade_and_downgrade(tmp_path: Path) -> None:
    """Migration 0010 creates and cleanly removes user_exams."""
    db_file = tmp_path / "mig0010.db"
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "0009_session_kind")
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    assert "user_exams" not in inspect(engine).get_table_names()

    command.upgrade(alembic_cfg, "0010_user_exams")
    assert "user_exams" in inspect(engine).get_table_names()

    command.downgrade(alembic_cfg, "0009_session_kind")
    assert "user_exams" not in inspect(engine).get_table_names()
    engine.dispose()
