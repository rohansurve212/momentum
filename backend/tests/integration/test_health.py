from fastapi.testclient import TestClient

from app.main import app


def test_health_returns_ok_with_working_database() -> None:
    client = TestClient(app)
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}
