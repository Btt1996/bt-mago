import sys, os, json, asyncio, httpx
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from app.providers.gemini import GeminiProvider, DEFAULT_MODEL
from app.main import get_provider

CHAT_JSON = {"candidates": [{"content": {"parts": [{"text": "Ahla! "}, {"text": "Labas?"}]}}]}
SSE_BODY = (
    'data: {"candidates": [{"content": {"parts": [{"text": "Bon"}]}}]}\n\n'
    'data: {"candidates": [{"content": {"parts": [{"text": "jour"}]}}]}\n\n'
    "data: [DONE]\n\n"
)


def _provider(handler):
    return GeminiProvider(api_key="test-key-not-real", model="gemini-test",
                          transport=httpx.MockTransport(handler))


def test_gemini_chat_maps_messages_and_extracts_text():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["key_header"] = request.headers.get("x-goog-api-key")
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json=CHAT_JSON)

    p = _provider(handler)
    out = asyncio.run(p.chat([
        {"role": "user", "content": "Ahla"},
        {"role": "assistant", "content": "Ahla bik"},
        {"role": "user", "content": "Chnahwelek?"},
    ]))
    assert out == "Ahla! Labas?"
    assert seen["url"].endswith("/models/gemini-test:generateContent")
    assert seen["key_header"] == "test-key-not-real"
    roles = [c["role"] for c in seen["body"]["contents"]]
    assert roles == ["user", "model", "user"]  # assistant -> model
    assert "BT MAGO" in seen["body"]["systemInstruction"]["parts"][0]["text"]


def test_gemini_stream_parses_sse():
    def handler(request: httpx.Request) -> httpx.Response:
        assert str(request.url).endswith(":streamGenerateContent?alt=sse")
        return httpx.Response(200, text=SSE_BODY,
                              headers={"Content-Type": "text/event-stream"})

    p = _provider(handler)

    async def collect():
        return [tok async for tok in p.stream([{"role": "user", "content": "Bonjour"}])]

    assert asyncio.run(collect()) == ["Bon", "jour"]


def test_gemini_http_error_propagates():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, json={"error": {"message": "rate limited"}})

    p = _provider(handler)
    try:
        asyncio.run(p.chat([{"role": "user", "content": "hi"}]))
        assert False, "expected HTTPStatusError"
    except httpx.HTTPStatusError as e:
        assert e.response.status_code == 429


def test_provider_selection_prefers_gemini(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("HUGGINGFACE_API_TOKEN", "test-token-not-real")
    p = get_provider()
    assert p.name == "gemini"
    assert p.model == DEFAULT_MODEL


def test_provider_selection_demo_default(monkeypatch):
    for var in ("GEMINI_API_KEY", "HUGGINGFACE_API_TOKEN", "OPENAI_API_KEY"):
        monkeypatch.delenv(var, raising=False)
    assert get_provider().name == "demo"
