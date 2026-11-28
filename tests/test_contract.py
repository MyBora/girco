from datetime import datetime, timedelta
import json

import httpx
import pytest

from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.adapters.llm import Perception
from agent.config import ROOT
from agent.core.compliance import Blocked
from agent.core.models import Quote
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.event_loop import collect
from agent.runtime.store import Store


async def test_published_examples_on_founder_journey():
    examples = json.loads((ROOT / "data/site/openapi-examples.json").read_text(encoding="utf8"))
    quote_example = examples["POST /quotes 200"]
    documented_quote = Quote.model_validate(quote_example)
    db = Store(":memory:")
    world = MockSandbox(db.db)
    world.data["now"] = quote_example["valid_as_of"] + "T10:00:00+00:00"
    observed = {}

    def record(request):
        response = world.handle(request)
        path = request.url.path.removeprefix("/api/v1")
        if path.endswith("/state"):
            path = "/runs/{run_id}/state"
        observed.setdefault(f"{request.method} {path} {response.status_code}", []).append(response.json())
        return response

    api = Sandbox("mock", db, transport=httpx.MockTransport(record))
    model = Perception(db)
    try:
        run, leads, tiers, campaigns = await bootstrap(api)
        j = Journey(api, model, run, leads[documented_quote.lead_id], tiers, campaigns, helper=True)
        assert (await j.run())["stage"] == "done"
        snapshot = await api.read(f"runs/{api.run}/state")
        for route, example in examples.items():
            for actual in observed[route]:
                assert example.keys() <= actual.keys(), route

        q, = observed["POST /quotes 200"]
        for field in quote_example.keys() - {"quote_id", "expires_at", "eligible_campaigns"}:
            assert q[field] == quote_example[field], field
        assert datetime.fromisoformat(q["expires_at"]) == documented_quote.expires_at
        assert sorted(q["eligible_campaigns"], key=lambda c: c["code"]) == sorted(quote_example["eligible_campaigns"], key=lambda c: c["code"])
        session, = observed["POST /simulations/start 202"]
        first = examples["POST /simulations/start 202"]
        assert session["state"] == first["state"] and session["human_participant"] is False
        assert session["next"]["speaker"] == "customer" and session["next"]["seq"] == first["next"]["seq"]
        assert [m["channel"] for m in observed["POST /messages 202"]] == ["whatsapp", "email"]
        assert all(m["status"] == "queued" for m in observed["POST /messages 202"])
        hold, = observed["POST /ticket-holds 201"]
        assert hold["availability_after"] == examples["POST /ticket-holds 201"]["availability_after"]
        assert datetime.fromisoformat(hold["expires_at"]) - world.now == timedelta(minutes=15)
        order, = snapshot["orders"]["items"]
        declared = examples["POST /orders/confirm 201"]
        assert all(order[k] == declared[k] for k in declared.keys() - {"order_id"})
        assert snapshot["orders"]["truncated"] is False and snapshot["counts"]["activities"] == 1
        assert snapshot["counts"]["messages_by_status"] == {"delivered": 2}
        assert not world.data["audit"]
    finally:
        await model.close()
        await api.close()
        db.close()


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
