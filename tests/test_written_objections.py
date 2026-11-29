import pytest

from test_m2 import elif_actor, setup
from test_track_b_checkout import inbound, written_offer


@pytest.mark.parametrize("channel,question,facts", [
    ("email", "Uçak ve otel bilete dahil mi?", ("uçak", "otel", "dahil değil")),
    ("whatsapp", "Yatırımcı görüşmesi garanti mi?", ("başvuru", "onay")),
    ("email", "English please. Is an investor meeting guaranteed?", ("apply", "approval")),
    ("whatsapp", "English please. Does the ticket include flights and hotels?", ("excludes", "flights", "hotel")),
])
async def test_question_on_quote_gets_facts_once_and_yes_to_facts_never_books(monkeypatch, channel, question, facts):
    async with setup() as (world, worker):
        lead, offer, qid = await written_offer(world, worker, monkeypatch, channel)
        inbound(world, lead, channel, offer["thread_id"], "question", question, reply_to=offer["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        answer, = [m for m in world.data["messages"].values() if m["message_id"] != offer["message_id"]]
        assert all(fact in answer["text"].casefold() for fact in facts), answer["text"]
        assert "?" not in answer["text"] and answer["thread_id"] == offer["thread_id"] and answer["channel"] == channel
        inbound(world, lead, channel, offer["thread_id"], "ack", "Yes", reply_to=answer["message_id"])
        state = await elif_actor(worker).run()
        assert state["asked_quote"] == qid and len(world.data["messages"]) == 2
        assert not any(world.data[k] for k in ("approvals", "holds", "orders"))


async def test_explicit_purchase_request_after_facts_uses_current_quote_and_sells_once(monkeypatch):
    async with setup() as (world, worker):
        lead, offer, qid = await written_offer(world, worker, monkeypatch)
        thread = offer["thread_id"]
        inbound(world, lead, "email", thread, "ask", "Otel dahil mi?", reply_to=offer["message_id"])
        await elif_actor(worker).run()
        answer, = [m for m in world.data["messages"].values() if m["message_id"] != offer["message_id"]]
        inbound(world, lead, "email", thread, "buy", "Tamam, alıyorum.", reply_to=answer["message_id"])
        state = await elif_actor(worker).run()
        assert not any(world.data[k] for k in ("approvals", "holds", "orders"))
        prompt = world.data["messages"][state["email"]["message_id"]]
        assert prompt["message_id"] != offer["message_id"] and prompt["message_id"] != answer["message_id"]
        assert qid in prompt["text"] and "2 × Founder Pass" in prompt["text"]
        assert f'{world.data["quotes"][qid]["final_price_usd"]:.2f} USD' in prompt["text"]
        inbound(world, lead, "email", thread, "confirm", "Evet", reply_to=prompt["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quote_id"] == qid and order["quantity"] == 2
        assert len(world.data["holds"]) == 1 and len(world.data["messages"]) == 3


async def test_withdrawn_permission_precedes_written_question(monkeypatch):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "ask", "Otel dahil mi?", reply_to=offer["message_id"])
        world.data["leads"][lead]["permissions"]["email"] = False
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 1 and not world.data["orders"] and not world.data["audit"]


@pytest.mark.parametrize("unrelated_outbound", [False, True])
async def test_only_known_fact_replies_can_intervene_before_an_explicit_reply_to_original_offer(monkeypatch, unrelated_outbound):
    async with setup() as (world, worker):
        lead, offer, qid = await written_offer(world, worker, monkeypatch, "whatsapp")
        thread = offer["thread_id"]
        parent = offer["message_id"]
        for index, question in enumerate(("Uçak ve otel dahil mi?", "Yatırımcı görüşmesi garanti mi?")):
            inbound(world, lead, "whatsapp", thread, f"ask_{index}", question, reply_to=parent)
            await elif_actor(worker).run()
            parent = list(world.data["messages"])[-1]
        assert len(world.data["messages"]) == 3
        inbound(world, lead, "whatsapp", thread, "unthreaded", "Evet")
        await elif_actor(worker).run()
        assert not world.data["approvals"]
        if unrelated_outbound:
            world.event("message.queued", lead, channel="whatsapp", thread_id=thread, message_id="other_outbound")
        inbound(world, lead, "whatsapp", thread, "yes_offer", "Evet", reply_to=offer["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 3
        if unrelated_outbound:
            assert not any(world.data[k] for k in ("approvals", "holds", "orders"))
        else:
            order, = world.data["orders"].values()
            assert order["quote_id"] == qid and order["quantity"] == 2


@pytest.mark.parametrize("ack_during_outage", [False, True])
async def test_restart_after_sandbox_accepts_fact_before_local_receipt(monkeypatch, ack_during_outage):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "ask", "Otel dahil mi?", reply_to=offer["message_id"])
        store = worker.api.store
        finish = store.finish

        def crash_on_receipt(key, result):
            if result.get("message_id"):
                raise RuntimeError("interrupted before receipt")
            finish(key, result)

        with monkeypatch.context() as patch:
            patch.setattr(store, "finish", crash_on_receipt)
            with pytest.raises(RuntimeError, match="interrupted"):
                await elif_actor(worker).run()
        if ack_during_outage:
            answer, = [m for m in world.data["messages"].values() if m.get("in_reply_to") == "ask"]
            inbound(world, lead, "email", offer["thread_id"], "ack", "Evet", reply_to=answer["message_id"])
        state = await elif_actor(worker).run()
        attempts = [key for method, route, body, key in world.calls if method == "POST" and route == "messages"
                    and body.get("in_reply_to") == "ask"]
        assert len(attempts) == (1 if ack_during_outage else 2) and len(set(attempts)) == 1
        assert state["touches"] == 2 and len(world.data["messages"]) == 2
        assert state["email"]["fact_replies"][0]["message_id"] in world.data["messages"]
        assert not any(world.data[k] for k in ("approvals", "holds", "orders"))


@pytest.mark.parametrize("permitted", [False, True])
async def test_requested_other_channel_is_respected_for_ticket_question(monkeypatch, permitted):
    async with setup() as (world, worker):
        lead, offer, qid = await written_offer(world, worker, monkeypatch)
        world.data["leads"][lead]["permissions"]["whatsapp"] = permitted
        inbound(world, lead, "email", offer["thread_id"], "ask", "Otel dahil mi? Sadece WhatsApp üzerinden gönderin.",
                reply_to=offer["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert not world.data["orders"] and not world.data["audit"]
        if not permitted:
            assert len(world.data["messages"]) == 1
            return
        other, = [m for m in world.data["messages"].values() if m["channel"] == "whatsapp"]
        assert "dahil değil" in other["text"] and "?" not in other["text"] and "in_reply_to" not in other
        inbound(world, lead, "whatsapp", other["thread_id"], "ack", "Evet", reply_to=other["message_id"])
        await elif_actor(worker).run()
        assert not world.data["approvals"] and len(world.data["messages"]) == 2
        inbound(world, lead, "whatsapp", other["thread_id"], "buy", "Tamam, alıyorum.", reply_to=other["message_id"])
        state = await elif_actor(worker).run()
        assert state["wa_offer"]["quote_id"] == qid and len(world.data["messages"]) == 3
        assert not world.data["orders"]
