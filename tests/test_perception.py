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
        return httpx.Response(200, json={"status": "completed", "usage": {"input_tokens": 15, "output_tokens": 4},
                                        "output": [{"type": "message", "content": [content]}]})
    db = Store(":memory:")
    p = Perception(db, "test-model", "test-token", httpx.MockTransport(handle))
    for _ in range(2):
        obs = await p.observe("Please email me.", "whatsapp", "en", "follow")
        assert obs.intent == ("unclear" if invalid else "channel")
    assert len(calls) == (2 if invalid else 1)
    assert p.usage["input_tokens"] == 15 * len(calls) and p.usage["output_tokens"] == 4 * len(calls)
    assert p.usage["cache_hits"] == p.usage["completed"] == int(not invalid)
    await p.close()
    db.close()


async def test_invalid_key_stops_paid_attempts_without_granting_approval():
    def unauthorized(request):
        return httpx.Response(401, json={"error": {"message": "private diagnostic"}})
    db = Store(":memory:")
    p = Perception(db, "test-model", "test-token", httpx.MockTransport(unauthorized))
    for _ in range(2):
        assert (await p.observe("I confirm", "email", "en", "confirm_order")).intent == "unclear"
    assert p.last_error == "HTTP 401" and p.usage["calls"] == 1
    await p.close()
    db.close()


async def test_simple_answers_are_local_except_for_explicit_checkout_confirmation():
    calls = []
    def confirm(request):
        fields = json.loads(json.loads(request.content)["input"])
        calls.append((fields["previous_action"], fields["customer_message"]))
        observation = {"intent": "accept", "channel": "none", "suppression": "none", "language": "en"}
        return httpx.Response(200, json={"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": json.dumps(observation)}]}]})
    db = Store(":memory:")
    model = Perception(db, "test", "test", httpx.MockTransport(confirm))
    try:
        for reply, channel, act, intent, target in [
            ("yes", "voice", "open", "unclear", "none"), ("okay", "voice", "fit", "offer_requested", "none"),
            ("sure", "whatsapp", "follow", "channel", "email"), ("okay", "email", "offer", "unclear", "none"),
            ("no", "email", "clarify", "decline", "none"),
        ]:
            obs = await model.observe(reply, channel, "en", act)
            assert (obs.intent, obs.channel) == (intent, target)
        for act in ("offer", "confirm_order"):
            assert (await model.observe("Yes", "email", "en", act)).intent == "accept"
        assert calls == [("confirm_order", "Yes")]
    finally:
        await model.close()
        db.close()
