"""Comprehensive tests for M32 accounts, Argon2id, sessions, CLI, and migration 0011."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, inspect, select, text

from app.auth import hash_session_token, verify_password
from app.config import Settings
from app.db import AuthSessionRow, UserRow, utc_now
from app.main import create_app


def _make_settings(tmp_path: Path, **overrides) -> Settings:
    params = {
        "app_env": "test",
        "fake_providers": True,
        "allow_unapproved_content": True,
        "database_url": f"sqlite:///{(tmp_path / 'acc.db').as_posix()}",
        "voices_dir": str(tmp_path / "no_voices"),
        "audio_cache_dir": str(tmp_path / "cache"),
        "registration_codes": "reg-secret-1,reg-secret-2",
        "invite_codes": "inv1",
        "terms_version": "1",
        "secret_key": "strong-test-secret",
        "login_rate_limit_max_attempts": 100,
    }
    params.update(overrides)
    return Settings(**params)


def _register_payload(**overrides) -> dict:
    data = {
        "registration_code": "reg-secret-1",
        "username": "Maya.K",
        "password": "correct horse battery staple",
        "password_confirm": "correct horse battery staple",
        "display_name": "Maya",
        "avatar_id": "avatar-03",
        "enrolled_profiles": ["de-goethe-a2"],
        "active_profile_id": "de-goethe-a2",
        "accepted_terms_and_age": True,
        "timezone": "Asia/Kolkata",
    }
    data.update(overrides)
    return data


def test_prod_refuses_default_secrets_and_reg_codes(tmp_path: Path) -> None:
    """In prod mode, default SECRET_KEY or REGISTRATION_CODES must refuse to start."""
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app(
            _make_settings(
                tmp_path,
                app_env="prod",
                fake_providers=False,
                secret_key="change-me",
            )
        )

    with pytest.raises(RuntimeError, match="REGISTRATION_CODES"):
        create_app(
            _make_settings(
                tmp_path,
                app_env="prod",
                fake_providers=False,
                secret_key="real-random-prod-secret",
                registration_codes="reg-code1",
            )
        )


def test_register_onboarding_unique_username_and_password_rules(tmp_path: Path) -> None:
    """Registration validates code/password/terms, enforces case-insensitive username, uses Argon2id."""
    cfg = _make_settings(tmp_path)
    app = create_app(cfg)
    with TestClient(app) as client:
        # Wrong registration code -> generic 401
        bad_code = client.post(
            "/api/auth/register", json=_register_payload(registration_code="wrong")
        )
        assert bad_code.status_code == 401

        # Password shorter than 10 chars rejected
        short_pw = client.post(
            "/api/auth/register",
            json=_register_payload(password="short", password_confirm="short"),
        )
        assert short_pw.status_code == 422

        # Password equal to username rejected
        same_pw = client.post(
            "/api/auth/register",
            json=_register_payload(
                username="longusername",
                password="longusername",
                password_confirm="longusername",
            ),
        )
        assert same_pw.status_code == 422

        # Must accept 18+ & Terms
        no_terms = client.post(
            "/api/auth/register",
            json=_register_payload(accepted_terms_and_age=False),
        )
        assert no_terms.status_code == 422

        # Valid registration (no composition rule required: lowercase passphrase!)
        ok = client.post("/api/auth/register", json=_register_payload())
        assert ok.status_code == 200
        body = ok.json()
        assert body["username"] == "Maya.K"
        assert body["display_name"] == "Maya"
        assert body["avatar_id"] == "avatar-03"
        assert body["timezone"] == "Asia/Kolkata"
        assert body["role"] == "user"
        assert body["needs_terms_acceptance"] is False

        # Verify Argon2id hash and absence of email/photo/occupation columns
        cols = {c["name"] for c in inspect(app.state.db_engine).get_columns("users")}
        assert "email" not in cols
        assert "occupation" not in cols
        assert "photo" not in cols
        with app.state.db_session_factory() as db:
            row = db.execute(
                select(UserRow).where(UserRow.username_lower == "maya.k")
            ).scalar_one()
            assert row.password_hash.startswith("$argon2id$")
            assert verify_password("correct horse battery staple", row.password_hash)

        # Case-insensitive duplicate username rejected with 409
        dup = client.post(
            "/api/auth/register",
            json=_register_payload(username="MAYA.k"),
        )
        assert dup.status_code == 409


def test_login_logout_expiry_rate_limit_and_owner_only_endpoint(tmp_path: Path) -> None:
    """Tests wrong password, rate limit, server-side logout invalidation, expiry, and owner gate."""
    cfg = _make_settings(tmp_path, login_rate_limit_max_attempts=5)
    app = create_app(cfg)
    with TestClient(app) as client:
        assert client.post("/api/auth/register", json=_register_payload()).status_code == 200

        # Non-owner forbidden from owner endpoint
        assert client.get("/api/owner/users").status_code == 403

        # Capture cookie and log out -> server session invalidated
        cookie_val = client.cookies.get(cfg.session_cookie_name)
        assert cookie_val
        assert client.post("/api/auth/logout").status_code == 200
        assert client.get("/api/auth/me").status_code == 401

        # Replaying revoked cookie must fail
        client.cookies.set(cfg.session_cookie_name, cookie_val)
        assert client.get("/api/auth/me").status_code == 401
        client.cookies.clear()

        # Promote user to owner in DB (mirrors CLI set-owner)
        with app.state.db_session_factory() as db:
            row = db.execute(
                select(UserRow).where(UserRow.username_lower == "maya.k")
            ).scalar_one()
            row.role = "owner"
            db.commit()

        # Login succeeds with case-insensitive username
        login_ok = client.post(
            "/api/auth/login",
            json={"username": "maya.k", "password": "correct horse battery staple"},
        )
        assert login_ok.status_code == 200
        assert client.get("/api/owner/users").status_code == 200

        # Expired server session rejected
        tok = client.cookies.get(cfg.session_cookie_name)
        assert tok
        with app.state.db_session_factory() as db:
            sess = db.get(AuthSessionRow, hash_session_token(tok))
            assert sess is not None
            sess.expires_at = utc_now() - timedelta(minutes=1)
            db.commit()
        assert client.get("/api/auth/me").status_code == 401

        # Rate limit triggers after configured attempts
        client.cookies.clear()
        statuses = [
            client.post(
                "/api/auth/login",
                json={"username": "maya.k", "password": "wrong-password-123"},
            ).status_code
            for _ in range(6)
        ]
        assert 401 in statuses
        assert 429 in statuses


def test_terms_version_bump_triggers_reacceptance(tmp_path: Path) -> None:
    """Increasing TERMS_VERSION flags existing users for renewed acceptance."""
    cfg_v1 = _make_settings(tmp_path, terms_version="1")
    app_v1 = create_app(cfg_v1)
    with TestClient(app_v1) as client:
        assert client.post("/api/auth/register", json=_register_payload()).status_code == 200
        cookie = client.cookies.get(cfg_v1.session_cookie_name)
        assert cookie

    cfg_v2 = _make_settings(tmp_path, terms_version="2")
    app_v2 = create_app(cfg_v2)
    with TestClient(app_v2) as client:
        client.cookies.set(cfg_v2.session_cookie_name, cookie)
        me = client.get("/api/auth/me")
        assert me.status_code == 200
        assert me.json()["needs_terms_acceptance"] is True

        accepted = client.post(
            "/api/auth/accept-terms", json={"accepted_terms_and_age": True}
        )
        assert accepted.status_code == 200
        assert accepted.json()["needs_terms_acceptance"] is False


def test_alembic_0011_migrates_seeded_display_name_users(tmp_path: Path) -> None:
    """Migration 0011 creates unique slugified needs_password users and links existing history."""
    db_file = tmp_path / "seeded.db"
    backend_dir = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")

    command.upgrade(alembic_cfg, "0010_user_exams")
    engine = create_engine(f"sqlite:///{db_file.as_posix()}")
    now = datetime.now(timezone.utc).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO sessions (id, profile_id, kind, display_name, started_at, status) "
                "VALUES ('s1', 'de-goethe-a2', 'exam', 'Alex One', :now, 'completed')"
            ),
            {"now": now},
        )
        conn.execute(
            text(
                "INSERT INTO attempts (id, profile_id, user_display_name, module, set_id, mode, started_at, answers_json, status) "
                "VALUES ('a1', 'de-goethe-a2', 'Alex One', 'lesen', 'set1', 'practice', :now, '{}', 'submitted')"
            ),
            {"now": now},
        )
        conn.execute(
            text(
                "INSERT INTO sessions (id, profile_id, kind, display_name, started_at, status) "
                "VALUES ('s2', 'de-goethe-a2', 'exam', 'alex one', :now, 'completed')"
            ),
            {"now": now},
        )

    command.upgrade(alembic_cfg, "0011_accounts")
    with engine.connect() as conn:
        users = conn.execute(
            text("SELECT id, username, needs_password, display_name FROM users ORDER BY username")
        ).fetchall()
        assert len(users) == 2
        assert {u[1] for u in users} == {"alex-one", "alex-one-2"}
        assert all(bool(u[2]) is True for u in users)

        sess_links = conn.execute(
            text("SELECT id, user_id FROM sessions ORDER BY id")
        ).fetchall()
        assert all(r[1] is not None for r in sess_links)
        att_links = conn.execute(
            text("SELECT id, user_id FROM attempts")
        ).fetchall()
        assert att_links[0][1] is not None

    command.downgrade(alembic_cfg, "0010_user_exams")
    assert "users" not in inspect(engine).get_table_names()
    engine.dispose()


def test_update_user_profile_updates_avatar_display_name_and_timezone(
    tmp_path: Path,
) -> None:
    """PATCH /api/user/profile updates avatar_id, display_name, and timezone on registered accounts."""
    cfg = _make_settings(tmp_path)
    app = create_app(cfg)
    client = TestClient(app)
    default_profile_id = client.get("/api/catalog").json()["default_profile_id"]
    reg = client.post(
        "/api/auth/register",
        json=_register_payload(
            username="ava.tester",
            display_name="Ava",
            avatar_id="avatar-01",
            enrolled_profiles=[default_profile_id],
            active_profile_id=default_profile_id,
        ),
    )
    assert reg.status_code == 200

    patch_res = client.patch(
        "/api/user/profile",
        json={
            "display_name": "Ava Updated",
            "avatar_id": "avatar-10",
            "timezone": "Asia/Kolkata",
        },
    )
    assert patch_res.status_code == 200
    body = patch_res.json()
    assert body["display_name"] == "Ava Updated"
    assert body["avatar_id"] == "avatar-10"
    assert body["timezone"] == "Asia/Kolkata"

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["avatar_id"] == "avatar-10"
    assert me.json()["display_name"] == "Ava Updated"

    # Renaming display_name must preserve attempts & enrolled exams.
    att = client.post(
        "/api/attempts",
        json={"module": "lesen", "set_id": "set1", "mode": "practice", "profile": default_profile_id},
    )
    assert att.status_code == 200
    patch_name = client.patch("/api/user/profile", json={"display_name": "Ava Renamed"})
    assert patch_name.status_code == 200
    hist = client.get(f"/api/history?profile={default_profile_id}")
    assert hist.status_code == 200
    assert any(item["id"] == att.json()["attempt_id"] for item in hist.json()["items"])
