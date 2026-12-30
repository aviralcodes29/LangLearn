from fastapi.testclient import TestClient
from app import db
from app.main import app

def test_missed_words_become_due(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        r = client.post("/api/register", json={"username": "tester", "password": "password123"})
        assert r.status_code == 201
        head = {"Authorization": f"Bearer {r.json()['token']}"}
        r = client.post("/api/lessons/es-food/submit", json={"answers": {}}, headers=head)
        assert r.json()["score"] == 0
        assert client.get("/api/dashboard", headers=head).json()["due"] == 5
        assert len(client.get("/api/review", headers=head).json()) == 5
