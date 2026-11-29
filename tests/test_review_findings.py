import asyncio
import json

import pytest
from hypothesis import given, strategies as st

from agent.runtime.event_loop import KNOWN, current_customer_answer
from agent.runtime.store import Store
from test_m2 import elif_actor, setup


def received(mid, seq, **fields):
    return {"event_id": "evt_" + mid, "event_type": "message.received", "sequence": seq,
            "message": {"message_id": mid, "text": "Yes", "direction": "inbound", "sender": "synthetic_customer_ai", **fields}}


def test_distinct_replies_with_ambiguous_order_cannot_authorize():
    yes = received("yes", 5)
    assert current_customer_answer([received("prior", 3), yes, yes], "yes")
    assert not current_customer_answer([yes, received("other", 5)], "yes")
    assert not current_customer_answer([yes, received("other", None)], "yes")
    assert not current_customer_answer([received("yes", 5, sender="system")], "yes")


def test_old_close_cannot_be_reactivated_by_an_explicit_late_reply():
    prompt = {"message_id": "price_one", "thread_id": "t"}
    old = {"event_type": "message.queued", "channel": "email", "thread_id": "t", "sequence": 1, **prompt}
    other = {**old, "sequence": 2, "message_id": "other_question"}
    late = {**received("yes", 3, in_reply_to="price_one"), "channel": "email", "thread_id": "t"}
    assert current_customer_answer([old, late], "yes", prompt)
    assert not current_customer_answer([old, other, late], "yes", prompt)


@given(st.permutations([("offer_yes", 42), ("other_channel", 45), ("old_question", 39), ("offer_yes", 42)]))
def test_newer_input_invalidates_yes_regardless_of_page_order(events):
    history = [received(mid, seq) for mid, seq in events]
    assert not current_customer_answer(history, "offer_yes")
    assert current_customer_answer(history, "other_channel")


async def test_newer_customer_event_while_hold_waits_for_limiter(monkeypatch):
    async with setup() as (world, worker):
        j = elif_actor(worker)
        api = worker.api
        write = j.write

        async def interleave(action, body, intent):
            if action != "hold":
                return await write(action, body, intent)
            refreshed = asyncio.Event()

            async def just_refreshed():
                refreshed.set()

            api.limiter.limit = 1
            async with api.limiter.slot():
                waiting = asyncio.create_task(api.write(action, body, j.ctx, intent, refresh=just_refreshed))
                await asyncio.wait_for(refreshed.wait(), timeout=2)
                change = world.event("message.received", j.lead_id, channel="whatsapp",
                                     message={"message_id": "changed", "text": "Wait, my partner needs to approve."})
                api.store.ingest(api.run, [change], None, KNOWN)
            return await waiting
        monkeypatch.setattr(j, "write", interleave)
        state = await j.run()
        assert state["stage"] == "stopped" and not state["accepted_label"]
        assert not world.data["holds"] and not world.data["orders"]
        assert not any(p in {"ticket-holds", "orders/confirm"} for _, p, _, _ in world.calls)


@pytest.mark.parametrize(("route", "field", "value"), [
    ("orders/confirm", "amount_usd", 1), ("orders/confirm", "amount_usd", None),
    ("ticket-holds", "quote_id", "unrelated"), ("ticket-holds", "expires_at", "tomorrow"),
])
async def test_inconsistent_receipt_goes_to_review_without_a_second_booking(monkeypatch, route, field, value):
    async with setup() as (world, worker):
        post = world.post

        def wrong_receipt(path, body, headers, method):
            status, reply = post(path, body, headers, method)
            return status, {**reply, field: value} if path == route else reply

        monkeypatch.setattr(world, "post", wrong_receipt)
        state = await elif_actor(worker).run()
        assert state["stage"] == "stopped" and state.get("handoff") and not state.get("order_id")
        await elif_actor(worker).run()
        assert len([a for a in world.data["activities"] if a["type"] == "follow_up_task"]) == 1
        assert sum(p == "orders/confirm" for _, p, _, _ in world.calls) == (route == "orders/confirm")


def test_existing_worker_db_backfills_new_unsubscribe_forms(tmp_path):
    path = tmp_path / "upgrade.sqlite"
    store = Store(path)
    item = received("old", 1, text="Beni listenizden çıkarın")
    with store.db:
        store.db.execute("INSERT INTO events VALUES(?,?,?,?,?)", ("run", "old", "lead", "message.received", json.dumps(item)))
        store.db.execute("PRAGMA user_version=1")
    store.close()
    upgraded = Store(path)
    try:
        assert upgraded.suppressed("run", "lead") == {"all"}
    finally:
        upgraded.close()
