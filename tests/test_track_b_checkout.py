from test_m2 import elif_actor, setup


def inbound(world, lead, channel, thread, mid, text, *, reply_to=None):
    message = {"message_id": mid, "text": text, "sender": "synthetic_customer_ai", "direction": "inbound"}
    if reply_to:
        message["in_reply_to"] = reply_to
    return world.event("message.received", lead, channel=channel, thread_id=thread, message=message)


async def written_offer(world, worker, monkeypatch, channel="email"):
    post = world.post

    def direct_offer(route, body, headers, method):
        code, result = post(route, body, headers, method)
        if route.endswith("/turns") and "teklifini istiyorum" in result["next"]["text"]:
            destination = "E-posta ile" if channel == "email" else "Sadece WhatsApp üzerinden"
            result["next"]["text"] = f"İki bilet için teklif istiyorum. {destination} gönderin."
        return code, result

    monkeypatch.setattr(world, "post", direct_offer)
    world.email_reply = world.wa_reply = ""
    actor = elif_actor(worker)
    world.data["leads"][actor.lead_id]["budget_usd"] = 1000
    state = await actor.run()
    assert state["stage"] == "accept" and len(world.data["messages"]) == 1
    return actor.lead_id, state["email" if channel == "email" else "wa_offer"], state["asked_quote"]


async def email_offer(world, worker, monkeypatch):
    return await written_offer(world, worker, monkeypatch)


async def test_new_channel_yes_clarifies_once_then_books_current_quote(monkeypatch):
    async with setup() as (world, worker):
        lead, _, qid = await email_offer(world, worker, monkeypatch)
        inbound(world, lead, "whatsapp", "wa_new", "wa_yes", "Evet")
        state = await elif_actor(worker).run()
        assert state["stage"] == "accept" and state["closing_channel"] == "whatsapp"
        prompt = state["wa_offer"]
        msg = world.data["messages"][prompt["message_id"]]
        assert msg["thread_id"] == "wa_new" and qid in msg["text"] and "2 × Founder Pass" in msg["text"]
        assert f'{world.data["quotes"][qid]["final_price_usd"]:.2f} USD' in msg["text"]
        assert not world.data["holds"] and not world.data["orders"]
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 2
        inbound(world, lead, "whatsapp", "wa_new", "wa_order", "Tamam, alıyorum.", reply_to=prompt["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quote_id"] == qid and order["quantity"] == 2
        assert len(world.data["holds"]) == 1 and len(world.data["messages"]) == 2


async def test_yes_to_program_on_other_channel_sends_only_program(monkeypatch):
    async with setup() as (world, worker):
        lead, _, _ = await email_offer(world, worker, monkeypatch)
        mid, thread = "program_question", "wa_program"
        world.data["messages"][mid] = dict(lead_id=lead, channel="whatsapp", message_id=mid,
                                            thread_id=thread, text="Programı göndereyim mi?")
        world.event("message.queued", lead, channel="whatsapp", thread_id=thread, message_id=mid)
        inbound(world, lead, "whatsapp", thread, "yes_program", "Evet", reply_to=mid)
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        answer, = [m for m in world.data["messages"].values() if m["message_id"] not in {mid}
                   and m["channel"] == "whatsapp"]
        assert answer["thread_id"] == thread and "program" in answer["text"] and "USD" not in answer["text"]
        assert not world.data["holds"] and not world.data["orders"]


async def test_current_order_question_stays_valid_when_answer_returns_to_its_thread(monkeypatch):
    async with setup() as (world, worker):
        lead, email, qid = await email_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", email["thread_id"], "switch", "Teklifi WhatsApp üzerinden gönderin.",
                reply_to=email["message_id"])
        state = await elif_actor(worker).run()
        assert state["closing_channel"] == "whatsapp"
        inbound(world, lead, "email", email["thread_id"], "yes_order", "Evet, siparişi onaylıyorum.",
                reply_to=email["message_id"])
        state = await elif_actor(worker).run()
        assert state["evidence"] == "yes_order" and state["order_id"]
        assert len(world.data["messages"]) == 2 and len(world.data["orders"]) == 1
        assert next(iter(world.data["orders"].values()))["quote_id"] == qid


async def test_late_email_yes_cannot_book_old_quantity_after_whatsapp_requote(monkeypatch):
    async with setup() as (world, worker):
        lead, email, old_quote = await email_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", email["thread_id"], "switch", "Teklifi WhatsApp üzerinden gönderin.",
                reply_to=email["message_id"])
        actor = elif_actor(worker)
        whatsapp = (await actor.run())["wa_offer"]
        inbound(world, lead, "whatsapp", whatsapp["thread_id"], "change", "Yes, for three tickets.",
                reply_to=whatsapp["message_id"])
        await actor.run()
        state = await actor.run()
        current = state["wa_offer"]
        assert current["quote_id"] != old_quote and world.data["quotes"][current["quote_id"]]["quantity"] == 3
        inbound(world, lead, "email", email["thread_id"], "late", "Yes", reply_to=email["message_id"])
        await actor.run()
        assert not world.data["holds"] and not world.data["orders"]
        inbound(world, lead, "whatsapp", current["thread_id"], "yes_three", "Yes", reply_to=current["message_id"])
        await actor.run()
        order, = world.data["orders"].values()
        assert order["quantity"] == 3 and order["quote_id"] == current["quote_id"]


async def test_whatsapp_yes_does_not_reopen_withdrawn_channel(monkeypatch):
    async with setup() as (world, worker):
        lead, _, _ = await email_offer(world, worker, monkeypatch)
        world.data["leads"][lead]["permissions"]["whatsapp"] = False
        inbound(world, lead, "whatsapp", "wa_new", "wa_yes", "Evet")
        await elif_actor(worker).run()
        assert [m["channel"] for m in world.data["messages"].values()] == ["email"]
        assert not world.data["holds"] and not world.data["orders"]


async def test_new_yes_after_answered_whatsapp_question_gets_one_clarification():
    async with setup() as (world, worker):
        world.email_reply = ""
        actor = elif_actor(worker)
        state = await actor.run()
        assert state["closing_channel"] == "email" and len(world.data["messages"]) == 2
        world.wa_reply = ""
        thread = state["wa"]["thread_id"]
        inbound(world, actor.lead_id, "whatsapp", thread, "new_yes", "Evet")
        await actor.run()
        state = await actor.run()
        assert state["wa_offer"]["thread_id"] == thread and state["wa_offer"]["quote_id"] == state["asked_quote"]
        assert len(world.data["messages"]) == 3 and not world.data["holds"] and not world.data["orders"]
