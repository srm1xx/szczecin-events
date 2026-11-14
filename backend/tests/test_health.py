from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_database_state() -> None:
    response = TestClient(app).get("/api/health")

    assert response.status_code in (200, 503)
    body = response.json()
    assert set(body) == {"status", "database", "pgvector"}
    if response.status_code == 200:
        assert body["pgvector"] is not None
