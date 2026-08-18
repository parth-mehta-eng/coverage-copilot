from fastapi.testclient import TestClient

from backend.app.main import app


def test_health_returns_ok() -> None:
    assert TestClient(app).get("/health").json() == {"status": "ok"}
