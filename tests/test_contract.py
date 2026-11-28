import httpx
import pytest

from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.core.compliance import Blocked
from agent.runtime.event_loop import collect
from agent.runtime.store import Store


async def test_mock_denies_prohibited_contact_and_no_approval():
    world = MockSandbox()
    async with httpx.AsyncClient(transport=world.transport, base_url="https://mock/api/v1/",
                                 headers={"Authorization": "Bearer mock"}) as client:
        async def post(path, body):
            return await client.post(path, json=body, headers={"Idempotency-Key": path})
        denied = await post("messages", {"lead_id": "lead_009", "channel": "whatsapp", "text": "hi"})
        assert denied.status_code == 403
        q = (await post("quotes", {"lead_id": "lead_014", "tier_id": "pass_founder",
                                  "campaign_code": "EARLY20"})).json()
        assert q["final_price_usd"] == 231.2
        h = (await post("ticket-holds", {"quote_id": q["quote_id"]})).json()
        response = await post("orders/confirm", {"quote_id": q["quote_id"], "hold_id": h["hold_id"]})
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "GUEST_CONFIRMATION_MISSING"
        assert not world.data["orders"]


async def test_cursor_duplicates_unknown_and_host_guard():
    world = MockSandbox()
    db = Store(":memory:")
    api = Sandbox("mock", db, transport=world.transport)
    api.run = world.data["run_id"]
    world.event("unrecognized", "lead_014")
    await collect(api)
    await collect(api)
    assert len(db.history(api.run, "lead_014")) == 1
    assert db.db.execute("SELECT kind FROM unknown_events").fetchone() == ("unrecognized",)
    for path in ["personas", "auth/keys", "https://example.org", "leads/..", "runs/../reset"]:
        with pytest.raises(Blocked):
            await api.read(path)
    await api.close()
    db.close()
