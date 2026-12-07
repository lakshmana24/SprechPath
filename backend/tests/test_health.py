"""Tests for health endpoint and settings loading."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_returns_backend_ok() -> None:
    """GET /api/health returns 200 with backend OK message."""
    app = create_app(Settings(app_env="test"))
    client = TestClient(app)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "backend OK",
        "env": "test",
    }


def test_settings_parses_csv_lists() -> None:
    """Comma-separated strings in env vars parse into lists cleanly."""
    cfg = Settings(
        invite_codes="alpha, beta , gamma",
        llm_models="m1,m2",
        cors_origins="http://localhost:5173,http://127.0.0.1:5173",
    )

    assert cfg.invite_codes == ["alpha", "beta", "gamma"]
    assert cfg.llm_models == ["m1", "m2"]
    assert cfg.cors_origins == ["http://localhost:5173", "http://127.0.0.1:5173"]
