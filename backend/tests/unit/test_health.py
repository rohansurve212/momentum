from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db import get_session
from app.main import app


def test_health_returns_503_when_database_is_unreachable() -> None:
    def raising_session() -> Generator[Session, None, None]:
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        yield  # pragma: no cover

    app.dependency_overrides[get_session] = raising_session
    try:
        client = TestClient(app)
        response = client.get("/api/health")
    finally:
        app.dependency_overrides.pop(get_session, None)

    assert response.status_code == 503
    assert response.json() == {"status": "error", "db": "error"}
