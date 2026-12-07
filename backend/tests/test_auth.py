"""Tests for invite-code login, signed cookies, /api/me, and login rate limiting."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _make_settings(**overrides: object) -> Settings:
    defaults: dict[str, object] = {
        "app_env": "test",
        "secret_key": "test-secret-key",
        "invite_codes": ["valid-code-1", "valid-code-2"],
        "login_rate_limit_max_attempts": 10,
        "login_rate_limit_window_seconds": 60,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def test_login_valid_invite_sets_cookie_and_allows_me() -> None:
    """Valid invite code sets an HttpOnly SameSite=Lax cookie and unlocks /api/me."""
    app = create_app(_make_settings())
    client = TestClient(app)

    res = client.post(
        "/api/login",
        json={"invite_code": "valid-code-1", "display_name": "  Anna  "},
    )

    assert res.status_code == 200
    assert res.json() == {"display_name": "Anna"}

    set_cookie = res.headers.get("set-cookie", "")
    assert "sprechpath_session=" in set_cookie
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json() == {"display_name": "Anna"}


def test_login_rejects_wrong_invite_code() -> None:
    """Wrong invite code returns 401 and sets no session cookie."""
    app = create_app(_make_settings())
    client = TestClient(app)

    res = client.post(
        "/api/login",
        json={"invite_code": "wrong-code", "display_name": "Anna"},
    )

    assert res.status_code == 401
    assert "set-cookie" not in res.headers
    assert client.get("/api/me").status_code == 401


def test_login_rejects_blank_display_name() -> None:
    """Whitespace-only display name is rejected with 422."""
    app = create_app(_make_settings())
    client = TestClient(app)

    res = client.post(
        "/api/login",
        json={"invite_code": "valid-code-1", "display_name": "   "},
    )

    assert res.status_code == 422


def test_me_rejects_tampered_cookie() -> None:
    """Tampered session cookie is rejected with 401."""
    app = create_app(_make_settings())
    client = TestClient(app)
    client.cookies.set("sprechpath_session", "tampered.token.value")

    res = client.get("/api/me")

    assert res.status_code == 401


def test_logout_clears_session() -> None:
    """POST /api/logout clears cookie so /api/me returns 401 afterwards."""
    app = create_app(_make_settings())
    client = TestClient(app)

    assert (
        client.post(
            "/api/login",
            json={"invite_code": "valid-code-1", "display_name": "Anna"},
        ).status_code
        == 200
    )
    assert client.get("/api/me").status_code == 200

    logout_res = client.post("/api/logout")
    assert logout_res.status_code == 200
    assert client.get("/api/me").status_code == 401


def test_login_rate_limit_blocks_excess_attempts() -> None:
    """Exceeding max login attempts per IP returns 429 with Retry-After header."""
    app = create_app(
        _make_settings(
            login_rate_limit_max_attempts=3,
            login_rate_limit_window_seconds=60,
        )
    )
    client = TestClient(app)

    for _ in range(3):
        res = client.post(
            "/api/login",
            json={"invite_code": "wrong", "display_name": "Anna"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/login",
        json={"invite_code": "valid-code-1", "display_name": "Anna"},
    )
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1
