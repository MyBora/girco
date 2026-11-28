import asyncio

import pytest

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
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
    assert state["turns"] == 3 and len(w.data["activities"]) == 1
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
