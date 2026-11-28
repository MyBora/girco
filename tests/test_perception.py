import json
import httpx
import pytest

from agent.adapters.llm import Perception
from agent.runtime.store import Store


@pytest.mark.parametrize("invalid", [False, True])
async def test_optional_openai_request_shape_cache_and_refusal(invalid):
    calls = []
    def handle(request):
        calls.append(request)
        body = json.loads(request.content)
        assert str(request.url) == "https://api.openai.com/v1/responses"
        assert body["store"] is False and body["text"]["format"]["strict"]
        assert "tools" not in body and "test-token" not in str(body)
        content = {"type": "refusal"} if invalid else {"type": "output_text", "text": json.dumps({
            "intent": "channel", "channel": "email", "suppression": "none", "language": "en"})}
        return httpx.Response(200, json={"status": "completed", "output": [{"type": "message", "content": [content]}]})
    db = Store(":memory:")
    p = Perception(db, "test-model", "test-token", httpx.MockTransport(handle))
    for _ in range(2):
        obs = await p.observe("Please email me.", "whatsapp", "en", "follow")
        assert obs.intent == ("unclear" if invalid else "channel")
    assert len(calls) == (2 if invalid else 1)
    await p.close()
    db.close()
