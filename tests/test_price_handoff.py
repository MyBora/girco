from datetime import timedelta

import pytest

from agent.core.acceptance import asks_ticket_price
from test_m2 import elif_actor, setup
from test_track_b_checkout import inbound


@pytest.mark.parametrize("text,expected", [
    ("Fiyat ne kadar? Bir indirim var mı?", True), ("How much is the ticket? Is there a discount?", True),
    ("Is the hotel price included?", False), ("Fiyat ne kadar? Yalnızca bilgi istiyorum.", False),
    ("Fiyat ne kadar? Beni bir daha aramayın.", False), ("I would buy only if you gave me a discount.", False),
])
def test_direct_ticket_price_question(text, expected):
    assert asks_ticket_price(text) is expected


@pytest.mark.parametrize("old_checkpoint", [True, False])
async def test_wa_price_question_keeps_the_sale_in_the_current_thread(monkeypatch, old_checkpoint):
    async with setup() as (world, worker):
        world.wa_reply = "Fiyat ne kadar? Bir indirim var mı?"
        actor = elif_actor(worker)
        if old_checkpoint:
            with monkeypatch.context() as patch:
                patch.setattr(actor, "answer_wa_price", lambda _: False)
                assert (await actor.run())["terminal"] == "email follow-up not requested"
        state = await elif_actor(worker).run()
        priced = [m for m in world.data["messages"].values() if "231.20 USD" in m["text"]]
        assert len(priced) == 1 and priced[0]["channel"] == "whatsapp" and priced[0]["thread_id"] == state["wa"]["thread_id"]
        assert state.get("wa_price_source") and len(world.data["quotes"]) == 1
        assert not world.data["holds"] and not world.data["orders"]
        offer = state["wa_offer"]
        inbound(world, actor.lead_id, "whatsapp", offer["thread_id"], "actual_buyer_yes",
                "Evet, siparişi onaylıyorum.", reply_to=offer["message_id"])
        await actor.run()
        assert len(world.data["orders"]) == 1


@pytest.mark.parametrize("change", ["expired", "revoked", "waiting", "booked"])
async def test_old_price_question_cannot_restart_after_conditions_change(monkeypatch, change):
    async with setup() as (world, worker):
        world.wa_reply = "How much is it?"
        actor = elif_actor(worker)
        with monkeypatch.context() as patch:
            patch.setattr(actor, "answer_wa_price", lambda _: False)
            state = await actor.run()
        if change == "expired":
            world.data["now"] = (world.now + timedelta(days=2)).isoformat()
        elif change == "revoked":
            world.event("consent.revoked", actor.lead_id, payload={"scope": "whatsapp"})
        elif change == "booked":
            world.data["leads"][actor.lead_id]["deal_stage"] = "booked"
        else:
            inbound(world, actor.lead_id, "whatsapp", state["wa"]["thread_id"], "wait", "Let me think about it.")
        await actor.run()
        assert len(world.data["messages"]) == 1 and not world.data["holds"] and not world.data["orders"]
