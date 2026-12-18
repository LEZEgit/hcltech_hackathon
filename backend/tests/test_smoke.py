from fastapi.testclient import TestClient

from src.main import app


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_api_key_required():
    with TestClient(app) as anon:
        assert anon.get("/documents").status_code == 401
        assert anon.get("/health").status_code == 200


def test_ingest_list_and_search(client):
    r = client.post("/documents", json={"title": "Notes", "text": "Qdrant stores vectors. " * 100})
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["chunk_count"] > 1

    assert any(d["id"] == doc["id"] for d in client.get("/documents").json())

    hits = client.get("/documents/search", params={"q": "vectors"}).json()
    assert hits and hits[0]["document_id"] == doc["id"]


def test_chat_reply(client, monkeypatch):
    import src.agents.chat as agent

    monkeypatch.setattr(agent, "chat", lambda message, thread_id: f"echo: {message}")
    r = client.post("/chat", json={"message": "hi", "thread_id": "t1"})
    assert r.json() == {"thread_id": "t1", "reply": "echo: hi"}


def test_chat_error_keeps_cors_headers(client, monkeypatch):
    import src.agents.chat as agent

    def boom(message, thread_id):
        raise RuntimeError("no key")

    monkeypatch.setattr(agent, "chat", boom)
    r = client.post("/chat", json={"message": "hi"}, headers={"Origin": "http://localhost:3000"})
    assert r.status_code == 502
    assert "no key" in r.json()["detail"]
    assert r.headers.get("access-control-allow-origin") == "*"


def test_upload(client):
    r = client.post("/documents/upload", files={"file": ("a.md", b"# Hello\nworld", "text/markdown")})
    assert r.status_code == 201, r.text
    assert r.json()["title"] == "a.md"
