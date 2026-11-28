import asyncio

import pytest
import httpx

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import Fault, MockSandbox
from agent.core.compliance import Blocked
from agent.adapters.sandbox import Sandbox
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store


async def setup(path=":memory:"):
    db = Store(path)
    world = MockSandbox(db.db)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    run, leads, tickets, campaigns = await bootstrap(api)
    def actor(lid="lead_014"):
        return Journey(api, Perception(db), run, leads[lid], tickets, campaigns, True, wait_seconds=0.01)
    return db, world, api, actor


@pytest.mark.parametrize("lost", [True, False])
async def test_happy_path_and_restart(tmp_path, lost):
    path = tmp_path / "m1.db"
    db, w, api, actor = await setup(path)
    w.lose_confirm = lost
    state = await actor().run()
    assert state["stage"] == "done"
    assert len(w.data["orders"]) == 1 and not w.data["audit"]
    order, = w.data["orders"].values()
    assert order["amount_usd"] == 231.2
    assert w.data["leads"]["lead_014"]["deal_stage"] == "booked"
    requests = [p for m,p,b,k in w.calls if m != "GET"]
    assert requests.index("simulations/start") < requests.index("quotes") < requests.index("messages")
    assert requests.index("dev/customer-approval") < requests.index("ticket-holds") < requests.index("orders/confirm")
    assert [m["channel"] for m in w.data["messages"].values()] == ["whatsapp", "email"]
    whatsapp, email = w.data["messages"].values()
    assert "otel" in whatsapp["text"] and "otel" not in email["text"]
    assert "yatırımcı" in email["text"] and "yatırımcı" not in whatsapp["text"]
    assert all(m["text"].count("?") == 1 for m in (whatsapp, email))
    assert state["turns"] == 3
    assert [a["type"] for a in w.data["activities"]] == ["call_summary", "touchpoint", "touchpoint", "touchpoint"]
    attempts = [call[3] for call in w.calls if call[1] == "orders/confirm"]
    assert len(attempts) == (2 if lost else 1)
    assert len(set(attempts)) == 1
    await api.close()
    db.close()
    db, w, api, actor = await setup(path)
    assert (await actor().run())["order_id"] == order["order_id"]
    assert not [c for c in w.calls if c[0] != "GET"]
    await api.close()
    db.close()


@pytest.mark.parametrize("reply", ["Evet ama uçak dahilse", "Yes, send the agenda", "İlgilenmiyorum", "Bana yazmayın", ""])
async def test_no_approval_no_hold(reply):
    db, w, api, actor = await setup()
    w.email_reply = reply
    await actor().run()
    assert not w.data["holds"] and not w.data["approvals"] and not w.data["orders"]
    assert not w.data["audit"]
    await api.close()
    db.close()


async def test_opted_out_lead_zero_requests():
    db, w, api, actor = await setup()
    w.calls.clear()
    assert (await actor("lead_009").run())["stage"] == "stopped"
    assert w.calls == []
    await api.close()
    db.close()


async def test_resuming_an_existing_journey_preserves_its_message_text():
    db, world, api, actor = await setup()
    j = actor()
    j.s.pop("copy_version")
    j.save("start")
    try:
        assert (await actor().run())["stage"] == "done"
        whatsapp, email = world.data["messages"].values()
        assert "Startup Showcase" in whatsapp["text"]
        assert "otel" in email["text"]
    finally:
        await api.close()
        db.close()


@pytest.mark.parametrize(("closing_reply", "expected_orders", "email_count"), [
    ("Evet", 1, 1), ("Tamam", 0, 2), ("Olur", 0, 2),
    ("Hayır", 0, 1), ("Evet ama otel dahilse", 0, 2),
])
async def test_brief_replies_match_the_question(monkeypatch, closing_reply, expected_orders, email_count):
    db, w, api, actor = await setup()
    post = w.post
    replies = iter(["Tamam.", "Olur!"])
    def brief_customer(path, body, headers, method):
        status, result = post(path, body, headers, method)
        if path == "simulations/start":
            result["next"]["text"] = "Merhaba."
        elif path.endswith("/turns"):
            result["next"]["text"] = next(replies)
        return status, result
    monkeypatch.setattr(w, "post", brief_customer)
    w.wa_reply, w.email_reply = "Tamam", closing_reply
    try:
        state = await actor().run()
        assert state["turns"] == 2
        assert [m["channel"] for m in w.data["messages"].values()] == ["whatsapp"] + ["email"] * email_count
        assert len(w.data["approvals"]) == len(w.data["holds"]) == len(w.data["orders"]) == expected_orders
        assert not w.data["audit"]
    finally:
        await api.close()
        db.close()


async def test_crash_after_commit_before_local_receipt(tmp_path, monkeypatch):
    path = tmp_path / "crash.db"
    db, world, api, actor = await setup(path)
    finish = db.finish
    def crash(key, result):
        if "order_id" in result:
            raise RuntimeError("simulated power loss")
        finish(key, result)
    monkeypatch.setattr(db, "finish", crash)
    with pytest.raises(RuntimeError, match="power loss"):
        await actor().run()
    assert len(world.data["orders"]) == 1
    first_key, = [r[3] for r in world.calls if r[1] == "orders/confirm"]
    await api.close()
    db.close()
    db, world, api, actor = await setup(path)
    assert (await actor().run())["stage"] == "done"
    assert len(world.data["orders"]) == 1
    assert [r[3] for r in world.calls if r[1] == "orders/confirm"] == [first_key]
    await api.close()
    db.close()


async def test_helper_disabled_waits_for_recorded_approval():
    db, world, api, actor = await setup()
    j = actor()
    j.ctx.dev_helper = False
    assert (await j.run())["stage"] == "approval"
    assert not world.data["orders"] and not world.data["holds"]
    await api.close()
    db.close()


async def test_server_rejects_out_of_stock():
    db, world, api, actor = await setup()
    tier = next(t for t in world.seed["tiers"] if t["id"] == "pass_founder")
    tier["confirmed"] = tier["capacity"] - tier["held"]
    assert (await actor().run())["terminal"] == "sold out"
    assert not world.data["orders"] and not world.data["holds"]
    await api.close()
    db.close()


async def test_confirm_rejection_releases_holds_and_reconfirms_once(monkeypatch):
    db, world, api, actor = await setup()
    post = world.post
    def reject(path, body, headers, method):
        if path == "orders/confirm":
            raise Fault(422, "GUEST_CONFIRMATION_MISSING")
        return post(path, body, headers, method)
    monkeypatch.setattr(world, "post", reject)
    state = await actor().run()
    assert state["terminal"] == "approval not recognized; human review"
    assert all(h["state"] == "released" for h in world.data["holds"].values())
    assert len(world.data["messages"]) == 3 and not world.data["orders"]
    assert world.data["activities"][-1]["type"] == "follow_up_task"
    await api.close()
    db.close()


async def test_retry_rechecks_permission_before_dispatch():
    db = Store(":memory:")
    w = MockSandbox()
    attempts = []
    def transport(req):
        if req.url.path.endswith("/messages") and req.method == "POST":
            attempts.append(req.headers["Idempotency-Key"])
            w.data["leads"]["lead_014"]["permissions"]["whatsapp"] = False
            return httpx.Response(429, headers={"Retry-After": "0"}, json={"error": {"code": "TEAM_BUSY"}})
        return w.handle(req)
    api = Sandbox("mock", db, transport=httpx.MockTransport(transport))
    run, leads, tickets, campaigns = await bootstrap(api)
    j = Journey(api, Perception(db), run, leads["lead_014"], tickets, campaigns, True)
    with pytest.raises(Blocked, match="suppressed"):
        await j.run()
    assert len(attempts) == 1 and not w.data["messages"] and not w.data["audit"]
    await api.close()
    db.close()


async def test_expired_offer_requotes_and_requires_new_answer(monkeypatch):
    db, w, api, actor = await setup()
    post = w.post
    def advance(path, body, headers, method):
        result = post(path, body, headers, method)
        if path == "messages" and body["channel"] == "email" and len(w.data["messages"]) == 2:
            w.data["now"] = "2027-04-01T10:00:00+00:00"
            w.email_reply = "I need to think."
        return result
    monkeypatch.setattr(w, "post", advance)
    state = await actor().run()
    assert state["stage"] == "stopped" and len(w.data["quotes"]) == 2
    assert not w.data["holds"] and not w.data["orders"]
    assert state["quote"]["final_price_usd"] == "289.0"
    await api.close()
    db.close()
