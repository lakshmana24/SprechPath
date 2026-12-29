"""Tests for SessionLimiter semaphore and WebSocket concurrent session cap."""

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.limits import SEAT_FULL_MESSAGE, SessionLimitError, SessionLimiter
from app.main import create_app


async def test_session_limiter_enforces_cap_and_releases() -> None:
    """SessionLimiter refuses (N+1)th holder and releases seats on exit."""
    limiter = SessionLimiter(max_sessions=2)

    assert await limiter.try_acquire() is True
    assert await limiter.try_acquire() is True
    assert limiter.active_count == 2

    # 3rd concurrent acquire fails immediately
    assert await limiter.try_acquire() is False

    limiter.release()
    assert limiter.active_count == 1
    assert await limiter.try_acquire() is True

    limiter.release()
    limiter.release()
    assert limiter.active_count == 0


async def test_session_limiter_hold_releases_on_exception() -> None:
    """SessionLimiter.hold() releases the seat even when the body raises."""
    limiter = SessionLimiter(max_sessions=1)

    with pytest.raises(RuntimeError, match="boom"):
        async with limiter.hold():
            assert limiter.active_count == 1
            raise RuntimeError("boom")

    assert limiter.active_count == 0
    async with limiter.hold():
        assert limiter.active_count == 1


async def test_session_limiter_hold_raises_friendly_error_when_full() -> None:
    """SessionLimiter.hold() raises SessionLimitError with the friendly message."""
    limiter = SessionLimiter(max_sessions=1)

    async with limiter.hold():
        with pytest.raises(SessionLimitError, match=SEAT_FULL_MESSAGE):
            async with limiter.hold():
                pass


def test_websocket_requires_authentication() -> None:
    """Unauthenticated WS /ws/exam receives unauthorized error and closes."""
    app = create_app(Settings(app_env="test", invite_codes=["code1"]))
    client = TestClient(app)

    with client.websocket_connect("/ws/exam") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "error"
        assert msg["code"] == "unauthorized"


def test_websocket_refuses_fourth_concurrent_session() -> None:
    """4th concurrent /ws/exam session is refused with seat-full error and released on close."""
    app = create_app(
        Settings(
            app_env="test",
            secret_key="test-secret",
            invite_codes=["code1"],
            max_concurrent_sessions=3,
            tts_provider="browser",
        )
    )
    client = TestClient(app)
    login_res = client.post(
        "/api/login",
        json={"invite_code": "code1", "display_name": "Tester"},
    )
    assert login_res.status_code == 200

    with (
        client.websocket_connect("/ws/exam") as ws1,
        client.websocket_connect("/ws/exam") as ws2,
        client.websocket_connect("/ws/exam") as ws3,
    ):
        assert ws1.receive_json()["part"] == "LOBBY"
        assert ws2.receive_json()["part"] == "LOBBY"
        assert ws3.receive_json()["part"] == "LOBBY"

        with client.websocket_connect("/ws/exam") as ws4:
            err = ws4.receive_json()
            assert err == {
                "type": "error",
                "code": "session_cap_reached",
                "message": SEAT_FULL_MESSAGE,
            }

    # After all 3 disconnect, a new session succeeds again
    with client.websocket_connect("/ws/exam") as ws_after:
        assert ws_after.receive_json()["part"] == "LOBBY"
