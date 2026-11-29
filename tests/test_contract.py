from datetime import datetime, timedelta
from decimal import Decimal
import json

import httpx
import pytest

from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox, SandboxError
from agent.adapters.llm import Perception
from agent.config import ROOT
from agent.core.compliance import WORKSPACE_VOICE, Blocked, budget_limit
from agent.core.crm import card_patch
from agent.core.models import Quote
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.event_loop import collect, current_customer_answer
from agent.runtime.store import Store


@pytest.mark.parametrize("kind,default_error,expected", [
    ("dev", "PERSONA_NOT_FOUND", ["default", "workspace"]),
    ("hidden", "PERSONA_NOT_FOUND", ["default"]),
    ("hidden", "LEAD_NOT_FOUND", ["default"]),
])
async def test_missing_persona_routes_only_after_definitive_failure(kind, default_error, expected):
    world, db = MockSandbox(), Store(":memory:")
    world.data["kind"] = kind
    world.wa_reply = ""
    starts = []
    def transport(req):
        if req.url.path.endswith("/simulations/start"):
            body = json.loads(req.content)
            if "persona_id" not in body:
                starts.append("default")
                return httpx.Response(404, json={"error": {"code": default_error}})
            assert body == WORKSPACE_VOICE
            starts.append("workspace")
        return world.handle(req)
    api = Sandbox("mock", db, transport=httpx.MockTransport(transport), expected_kind=kind)
    model = Perception(db)
    try:
        run, leads, tiers, campaigns = await bootstrap(api)
        case = {"id": "sc_13", "visibility": "open", "lead_id": "lead_014"} if kind == "dev" else None
        journey = Journey(api, model, run, leads["lead_014"], tiers, campaigns, open_scenario=case, wait_seconds=0)
        if default_error == "LEAD_NOT_FOUND":
            with pytest.raises(SandboxError, match="LEAD_NOT_FOUND"):
                await journey.run()
            assert not world.data["messages"]
        else:
            state = await journey.run()
            assert len(world.data["sessions"]) == int(kind == "dev")
            assert len(world.data["messages"]) == 1
            assert state["stage"] == ("wa_reply" if kind == "dev" else "intro_wait")
        assert starts == expected and not world.data["audit"]
    finally:
        await api.close()
        await model.close()
        db.close()


@pytest.mark.parametrize("reply,expected_stage", [
    ("", "intro_wait"), ("Founder Pass teklifini istiyorum.", "accept"),
    ("Uçak ve otel dahil mi?", "intro_wait"), ("Bana bir daha yazmayın.", "stopped")])
async def test_open_dev_written_contact_after_missing_voice_persona(reply, expected_stage):
    world, db = MockSandbox(), Store(":memory:")
    world.wa_reply = reply
    sent = []
    starts = []

    def transport(req):
        if req.url.path.endswith("/simulations/start"):
            starts.append((json.loads(req.content), req.headers["Idempotency-Key"]))
            return httpx.Response(404, json={"error": {"code": "PERSONA_NOT_FOUND"}})
        if req.method == "POST" and req.url.path.endswith("/messages"):
            sent.append(json.loads(req.content))
            if len(sent) > 1:
                world.wa_reply = ""
        return world.handle(req)

    api = Sandbox("mock", db, transport=httpx.MockTransport(transport))
    model = Perception(db)
    try:
        run, leads, tiers, campaigns = await bootstrap(api)
        args = (api, model, run, leads["lead_014"], tiers, campaigns)
        with pytest.raises(SandboxError, match="PERSONA_NOT_FOUND"):
            await Journey(*args, wait_seconds=0).run()
        assert not sent
        case = {"id": "sc_13", "lead_id": "lead_014", "visibility": "open"}
        # A separate fresh run for the named scenario uses its own idempotency key.
        world.data["run_id"] = "open-lab"
        api.run = None
        run, leads, tiers, campaigns = await bootstrap(api)
        journey = Journey(api, model, run, leads["lead_014"], tiers, campaigns, open_scenario=case, wait_seconds=0)
        state = await journey.run()
        assert starts[-1][0] == WORKSPACE_VOICE and "persona_id" not in starts[-2][0]
        assert starts[-1][1] != starts[-2][1] and set(state["voice_start_errors"]) == {"workspace", "default"}
        assert state["stage"] == expected_stage
        assert len(sent) == (2 if reply.startswith(("Founder", "Uçak")) else 1)
        assert not world.data["sessions"] and not world.data["orders"]
        assert all(row["type"] != "call_summary" for row in world.data["activities"])
        count = len(sent)
        await journey.run()
        assert len(sent) == count
    finally:
        await model.close()
        await api.close()
        db.close()


def test_hosted_flat_events_link_replies_and_restore_old_opt_out(tmp_path):
    path = tmp_path / "events.sqlite"
    db = Store(path)
    prompt = dict(message_id="out", channel="whatsapp", thread_id="thread")
    sent = dict(run_id="dev", lead_id="lead", event_id="e1", sequence=1,
                event_type="message.queued", payload=prompt)
    reply = dict(run_id="dev", lead_id="lead", event_id="e2", sequence=2, event_type="message.received",
                 payload={**prompt, "message_id": "in", "in_reply_to": "out", "direction": "inbound",
                          "sender": "synthetic_customer_ai", "text": "Bana WhatsApp üzerinden yazmayın."})
    try:
        db.ingest("dev", [sent, reply], "2", {"message.queued", "message.received"})
        assert current_customer_answer(db.history("dev", "lead"), "in", prompt)
        assert "whatsapp" in db.suppressed("dev", "lead")
        with db.db:
            db.db.execute("DELETE FROM dnc")
            db.db.execute("PRAGMA user_version=3")
    finally:
        db.close()
    db = Store(path)
    try:
        assert "whatsapp" in db.suppressed("dev", "lead")
    finally:
        db.close()


@pytest.mark.parametrize("mismatch", [False, True])
async def test_partial_hosted_lead_requires_same_version_run_state(mismatch):
    world, db = MockSandbox(), Store(":memory:")

    def partial(request):
        response = world.handle(request)
        if request.url.path.endswith("/leads/lead_009"):
            card = response.json()
            for field in ("permissions", "deal_stage", "budget_usd", "notes", "next_action", "key_objection"):
                card.pop(field, None)
            if mismatch:
                card["version"] += 1
            return httpx.Response(200, json=card)
        return response

    api = Sandbox("mock", db, transport=httpx.MockTransport(partial))
    try:
        if mismatch:
            with pytest.raises(Blocked, match="No matching current lead state"):
                await bootstrap(api, only_lead="lead_009")
        else:
            run, leads, tiers, campaigns = await bootstrap(api, only_lead="lead_009")
            lead = leads["lead_009"]
            assert lead.partial_crm and lead.permissions.opted_out_all and lead.budget_usd is None
            assert budget_limit(lead) is None
            assert budget_limit(lead, {"budget_evidence": {"amount": "100"}}) == Decimal(100)
            assert card_patch(lead, dict(source="test", summary="note", baseline={"next_action": None},
                                         fields={"next_action": "follow up"})) == {}
            concern = dict(source="buyer", summary="question", baseline={}, fields={"key_objection": "What is included?"})
            assert card_patch(lead, concern) == {}
            assert card_patch(lead, concern, "What is included?") == concern["fields"]
            assert card_patch(lead.model_copy(update={"version": 2}), concern, "What is included?") == {}
            case = {"id": "sc_05", "visibility": "open", "lead_id": lead.id}
            for invalid in (dict(case, visibility="hidden"), dict(case, lead_id="lead_014")):
                with pytest.raises(Blocked, match="Scenario is not open"):
                    Journey(api, None, run, lead, tiers, campaigns, open_scenario=invalid)
            journey = Journey(api, None, run, lead, tiers, campaigns, open_scenario=case)
            assert (await journey.run())["stage"] == "stopped"
        assert all(method == "GET" for method, *_ in world.calls)
    finally:
        await api.close()
        db.close()


async def test_unversioned_hosted_directory_uses_state_permissions():
    world, db = MockSandbox(), Store(":memory:")

    def directory(request):
        response = world.handle(request)
        if request.url.path.endswith("/leads"):
            page = response.json()
            for row in page["data"]:
                for field in ("version", "permissions", "deal_stage"):
                    row.pop(field, None)
            return httpx.Response(200, json=page)
        return response

    api = Sandbox("mock", db, transport=httpx.MockTransport(directory))
    try:
        _, leads, _, _ = await bootstrap(api)
        assert leads["lead_009"].partial_crm
        assert leads["lead_009"].permissions.opted_out_all
        assert all(method == "GET" for method, *_ in world.calls)
    finally:
        await api.close()
        db.close()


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
        case = {"id": "sc_13", "visibility": "open", "lead_id": documented_quote.lead_id}
        j = Journey(api, model, run, leads[documented_quote.lead_id], tiers, campaigns, helper=True,
                    open_scenario=case)
        assert (await j.run())["stage"] == "done"
        start, = [body for method, route, body, _ in world.calls if route == "simulations/start"]
        assert start == {"lead_id": documented_quote.lead_id, "mode": "ai_to_ai_voice", "scenario_id": "sc_13"}
        with pytest.raises(Blocked, match="another test"):
            await Journey(api, model, run, leads[documented_quote.lead_id], tiers, campaigns,
                          open_scenario=dict(case, id="sc_02")).run()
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
        assert snapshot["orders"]["truncated"] is False and snapshot["counts"]["activities"] == 4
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
