from datetime import timedelta

import pytest

from agent.adapters.llm import local
from agent.core.acceptance import asks_for_time
from agent.core.channels import journey_message
from agent.core.crm import handoff_reason
from agent.runtime.actor import bootstrap
from test_m2 import elif_actor, setup


@pytest.mark.parametrize("language", ["tr", "en"])
@pytest.mark.parametrize("response", ["yes", "interested", "decline_quote", "no_purchase", "facts_only", "conditional", "defer"])
async def test_late_travel_objection_has_one_path_to_a_priced_close(monkeypatch, language, response):
    tr = language == "tr"
    yes = "Evet" if tr else "Yes"
    decline = "Hayır, teşekkürler." if tr else "No, thanks."
    waiting = "Ben size dönerim." if tr else "I will get back to you."
    continued = "Evet, ilgileniyorum." if tr else "Yes, I'm still interested."
    hotel = "Otel bilete dahil mi?" if tr else "Is the hotel included?"
    if response == "facts_only":
        hotel = ("Sadece bilmek istiyorum. " if tr else "I just want to know. ") + hotel
    replies = ["Dinliyorum." if tr else "I'm listening.", hotel,
               {"interested": continued, "conditional": "Ancak otel dahilse." if tr else "Only if the hotel is included.",
                "defer": waiting}.get(response, yes), decline if response == "decline_quote" else yes]
    async with setup() as (world, worker):
        lead = world.data["leads"]["lead_014"]
        lead.update(preferred_language=language)
        lead["permissions"]["whatsapp"] = False
        worker.run, worker.leads, worker.tickets, worker.campaigns = await bootstrap(worker.api)
        world.email_reply = ""
        post, turns = world.post, []

        def voice_reply(path, body, headers, method):
            code, row = post(path, body, headers, method)
            if path.endswith("/turns"):
                turns.append(body["text"])
                row["next"]["text"] = replies[len(turns) - 1] if len(turns) <= len(replies) else decline
            return code, row

        monkeypatch.setattr(world, "post", voice_reply)
        actor = elif_actor(worker)
        state = await actor.run()
        assert ("dahil değil" if tr else "excludes") in turns[2].lower()
        assert not world.data["holds"] and not world.data["orders"]
        if response in {"facts_only", "conditional", "defer"}:
            assert len(turns) == 3 and not world.data["quotes"] and not world.data["messages"]
            return
        assert len(turns) == 4 and ("teklif" if tr else "quote") in turns[3].lower() and turns[3].endswith("?")
        if response == "decline_quote":
            assert not world.data["quotes"] and not world.data["messages"]
            return
        offer, = world.data["messages"].values()
        quote, = world.data["quotes"].values()
        assert offer["channel"] == "email" and offer["status"] == "delivered"
        assert quote["quote_id"] in offer["text"] and "231.20 USD" in offer["text"]
        assert ("onaylıyor musunuz" if tr else "confirm") in offer["text"].lower()
        assert state["stage"] == "accept"
        customer = waiting if response == "no_purchase" else ("Siparişi onaylıyorum." if tr else "I confirm this order.")
        world.event("message.received", actor.lead_id, channel="email", thread_id=offer["thread_id"],
                    message=dict(message_id="after_price", text=customer, sender="synthetic_customer_ai", direction="inbound",
                                 in_reply_to=offer["message_id"]))
        await elif_actor(worker).run()
        state = await elif_actor(worker).run()
        if response == "no_purchase":
            assert not world.data["holds"] and not world.data["orders"] and len(world.data["messages"]) == 1
        else:
            order, = world.data["orders"].values()
            assert order["quote_id"] == quote["quote_id"] and order["order_id"] == state["order_id"]
            assert len(world.data["holds"]) == 1


@pytest.mark.parametrize(("channel", "question"), [
    ("voice", "Üç bilet için şirket adına özel fatura düzenler misiniz?"),
    ("email", "Can we pay by purchase order?"),
])
async def test_procurement_request_creates_one_handoff(channel, question, monkeypatch):
    async with setup() as (world, worker):
        if channel == "voice":
            post = world.post

            def ask(route, body, headers, method):
                code, result = post(route, body, headers, method)
                if route == "simulations/start":
                    result["next"]["text"] = question
                return code, result

            monkeypatch.setattr(world, "post", ask)
        else:
            world.email_reply = question
        state = await elif_actor(worker).run()
        assert state["stage"] == "stopped" and state.get("handoff")
        await elif_actor(worker).run()
        task, = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
        assert question in task["summary"] and task["due_at"] == (world.now + timedelta(days=1)).isoformat()
        assert not world.data["holds"] and not world.data["orders"]
        if channel == "voice":
            assert not world.data["quotes"] and not world.data["messages"]
        for ordinary in ("Üç bilet için teklif istiyorum.", "No invoice needed. Send a quote.",
                         "Kurumsal fatura gerekmiyor.", "My team wants two tickets."):
            assert handoff_reason(ordinary) is None


async def test_buyer_can_pause_then_approve_in_the_same_thread():
    async with setup() as (world, worker):
        world.email_reply = "Önce ortağımla görüşmem lazım."
        actor = elif_actor(worker)
        state = await actor.run()
        assert state["stage"] == "accept" and not state.get("reconfirmed")
        prompt = state["email"]
        message_count = len(world.data["messages"])
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == message_count and not world.data["holds"]
        notes = [row for row in world.data["activities"] if world.email_reply in row["summary"]]
        assert len(notes) == 1 and world.data["leads"][actor.lead_id]["next_action"] == "Müşterinin kararını bekle"
        world.event("message.received", actor.lead_id, channel="email", thread_id=prompt["thread_id"],
                    message={"message_id": "after_discussion", "text": "Evet, onaylıyorum.", "direction": "inbound", "sender": "synthetic_customer_ai",
                             "in_reply_to": prompt["message_id"]})
        await elif_actor(worker).run()
        assert len(world.data["orders"]) == 1 and len(world.data["messages"]) == message_count


def test_matching_explains_the_ticket_benefit_and_preserves_old_turns():
    assert local("Eşleştirme garanti mi?", "voice", "tr").intent == "matching"
    assert local("Can I apply for matchmaking?", "voice", "en").intent == "matching"
    assert local("Can you guarantee my visa?", "voice", "en").intent != "matching"
    assert local("Yatırımcı biletinin fiyatı nedir?", "voice", "tr").intent != "matching"
    for lang, founder, investor, approval in (
            ("tr", "kurucu oturum", "Investor Lounge", "onay"),
            ("en", "founder sessions", "Investor Lounge", "approval")):
        for tier, benefit in (("pass_founder", founder), ("pass_investor", investor)):
            state = {"tier": tier, "language": lang, "copy_version": 4, "catalog_version": 7,
                     "ticket_includes": ["Founder Sessions"] if tier == "pass_founder" else ["Investor Lounge"]}
            text = journey_message("matching", state, business_version=7)
            assert benefit in text and approval in text and text.count("?") == 1
            assert benefit not in journey_message("matching", {**state, "copy_version": 3}, business_version=7)
            assert benefit not in journey_message("matching", {**state, "ticket_includes": []}, business_version=7)
            assert benefit not in journey_message("matching", state, business_version=8)
        for tier in ("pass_community", "pass_student"):
            state = {"tier": tier, "language": lang, "copy_version": 4}
            assert journey_message("matching", state) == journey_message("matching", {**state, "copy_version": 3})


async def test_time_request_on_whatsapp_waits_without_a_second_message():
    async with setup() as (world, worker):
        world.wa_reply = "Let me discuss it with my team first."
        actor = elif_actor(worker)
        assert (await actor.run())["stage"] == "wa_reply"
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 1 and not world.data["holds"] and not world.data["orders"]
        assert asks_for_time("Bir düşüneyim.") and asks_for_time("I’ll think about it.")
        assert not asks_for_time("Ortağıma göndermek için teklifi e-postayla paylaşın.")


async def test_voice_buyer_considering_matchmaking_ends_without_a_followup(monkeypatch):
    async with setup() as (world, worker):
        post = world.post

        def wait_after_matching(route, body, headers, method):
            code, result = post(route, body, headers, method)
            if route.endswith("/turns") and "kontenjana" in body["text"]:
                assert "kurucu oturumlarına" in body["text"] and "onayına" in body["text"]
                result["next"]["text"] = "Bir düşüneyim."
            return code, result

        monkeypatch.setattr(world, "post", wait_after_matching)
        actor = elif_actor(worker)
        assert (await actor.run())["terminal"] == "customer considering"
        assert not any(world.data[k] for k in ("quotes", "messages", "holds", "orders"))
        assert "süre istedi" in world.data["leads"][actor.lead_id]["next_action"]
