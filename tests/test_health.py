from fastapi.testclient import TestClient

from app.main_app import app


def test_health_returns_ok() -> None:
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert isinstance(body["ai_configured"], bool)
    assert isinstance(body["embeddings_configured"], bool)
