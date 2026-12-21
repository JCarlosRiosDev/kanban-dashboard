from fastapi.testclient import TestClient

from app.main import app


def test_boot():
    for path in ["health", "ready"]:
        assert TestClient(app).get("/api/v1/" + path).status_code == 200
