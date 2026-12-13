import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from fastapi.testclient import TestClient
from app.main import app
from app.language import detect_language
from conftest import authenticate
c = authenticate(TestClient(app))

def test_health():
    r = c.get("/health"); assert r.status_code == 200 and r.json()["status"] == "ok"

def test_models():
    assert c.get("/api/models").status_code == 200

def test_chat_english():
    r = c.post("/api/chat", json={"message": "Hello, who was Mago?"})
    assert r.status_code == 200 and "Mago" in r.json()["reply"]

def test_chat_stream():
    with c.stream("POST", "/api/chat/stream", json={"message": "Ahla, chnahwelek?"}) as r:
        body = "".join(r.iter_text())
    assert "data:" in body and '"done": true' in body

def test_language_detection():
    assert detect_language("Ahla bik, chnahwelek? Labas?") == "derja"
    assert detect_language("مرحبا، كيف حالك اليوم؟") == "arabic"
    assert detect_language("Bonjour, comment allez-vous? Merci") == "french"
    assert detect_language("Hello, how are you today?") == "english"

def test_conversation_crud():
    cid = c.post("/api/conversations", json={"title": "t"}).json()["id"]
    assert c.get(f"/api/conversations/{cid}").status_code == 200
    assert c.delete(f"/api/conversations/{cid}").json()["deleted"] == cid
