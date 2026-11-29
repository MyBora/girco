"""Business counterexamples at the priced offer, using the real actor and local transport."""
import pytest

from agent.core.acceptance import explicit_yes, opt_out
from agent.core.offers import requested_quantity
from agent.runtime.event_loop import collect
from test_m2 import elif_actor, setup
from test_track_b_checkout import inbound, written_offer


@pytest.mark.parametrize("channel", ["email", "whatsapp"])
@pytest.mark.parametrize("text", [
    "Yes, please book it.", "Please go ahead and place this order.",
    "Please place the order.", "Evet, bu siparişi onaylıyorum.",
    "Lütfen siparişi oluşturun.", "I confirm this order.",
])
async def test_direct_purchase_instruction_closes_current_quote(monkeypatch, text, channel):
    async with setup() as (world, worker):
        lead, offer, quote = await written_offer(world, worker, monkeypatch, channel)
        inbound(world, lead, channel, offer["thread_id"], "buyer", text, reply_to=offer["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quote_id"] == quote and order["quantity"] == 2
        assert len(world.data["holds"]) == len(world.data["messages"]) == 1


@pytest.mark.parametrize("text", [
    "Please place the order only if breakfast is included.", "Could you please book it?",
    "My director said: please place the order.", "Please place the previous order.",
    "Evet, bu siparişi onaylıyorum desem ne olur?", "Siparişi oluşturun demedim.",
    "I'm checking the price. Please don't book the ticket.", "I confirm receipt of the quote.",
])
async def test_question_reported_speech_or_old_offer_cannot_close(monkeypatch, text):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "reader", text, reply_to=offer["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert not world.data["orders"] and not world.data["approvals"] and not world.data["holds"]


REVIEW_CASES = [
    "Sorry, you've got the wrong number. Please send the quote by email.",
    "Wrong person. Please contact my colleague instead.",
    "Yanlış kişiye yazdınız. Teklifi e-postayla gönderin.",
    "Please email my colleague instead. Their address is colleague@example.invalid.",
    "Benim yerime iş arkadaşıma yazın.",
    "I already have a ticket for this event.",
    "Bu etkinlik için biletimi zaten aldım.",
]


@pytest.mark.parametrize("channel", ["email", "whatsapp"])
@pytest.mark.parametrize("text", REVIEW_CASES)
async def test_reference_to_wrong_recipient_or_existing_purchase_freezes_sales(monkeypatch, channel, text):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch, channel)
        card = world.data["leads"][lead]
        budget = card["budget_usd"]
        inbound(world, lead, channel, offer["thread_id"], "review", text, reply_to=offer["message_id"])
        inbound(world, lead, channel, offer["thread_id"], "budget", "My budget is $888.", reply_to=offer["message_id"])
        inbound(world, lead, channel, offer["thread_id"], "yes", "I confirm this order.", reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert state["stage"] == "stopped" and state.get("handoff")
        assert not world.data["orders"] and not world.data["approvals"] and not world.data["holds"]
        assert len(world.data["messages"]) == len(world.data["quotes"]) == 1
        tasks = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
        assert len(tasks) == 1 and "colleague@example.invalid" not in tasks[0]["summary"]
        assert card["deal_stage"] != "booked" and card["budget_usd"] == budget


@pytest.mark.parametrize("text", ["You've reached the wrong person.", "Bu etkinlik için zaten biletim var."])
async def test_identity_and_existing_ticket_end_voice_before_pitch(monkeypatch, text):
    async with setup() as (world, worker):
        post = world.post
        def answer(route, body, headers, method):
            status, result = post(route, body, headers, method)
            if route == "simulations/start":
                result["next"]["text"] = text
            return status, result
        monkeypatch.setattr(world, "post", answer)
        state = await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert state["stage"] == "stopped" and state.get("handoff")
        session, = world.data["sessions"].values()
        assert not session["active"] and session["turns"] == 0
        assert not world.data["messages"] and not world.data["quotes"] and not world.data["orders"]


@pytest.mark.parametrize("text", [
    "My colleague already has a ticket for this event.", "I bought a ticket last year.",
    "I haven't bought a ticket for this event.", "I'll forward the quote to my colleague myself.",
    "If this is the wrong number, let me know.", "İş arkadaşım bu etkinlik için biletini aldı.",
    "Don't contact my colleague. I'll handle my own order.",
])
async def test_actual_buyer_can_still_close_after_background_information(monkeypatch, text):
    async with setup() as (world, worker):
        lead, offer, quote = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "background", text, reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        assert not state.get("handoff") and not world.data["orders"]
        latest = list(world.data["messages"].values())[-1]
        inbound(world, lead, "email", latest["thread_id"], "purchase", "I confirm this order.",
                reply_to=latest["message_id"])
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quote_id"] == quote


@pytest.mark.parametrize("text,scope", [
    ("Don't contact my colleague.", None),
    ("Don't contact my colleague. Don't email me again.", "email"),
    ("Don't contact my colleague or me.", "all"),
    ("Don't contact my colleague. Or me either.", "all"),
    ("Don't contact me. Email my colleague instead.", "all"),
    ("Bana ulaşmayın. Arkadaşıma yazın.", "all"),
])
def test_whose_contact_is_withdrawn(text, scope):
    assert opt_out(text, "whatsapp") == scope


@pytest.mark.parametrize("text,count", [
    ("My colleague bought four tickets.", None),
    ("I bought three tickets last year.", None),
    ("Geçen yıl üç bilet aldım.", None),
    ("I don't need five tickets.", None),
    ("My colleague bought four tickets. Please quote three tickets.", 3),
    ("I need three tickets, not five tickets.", 3),
    ("Please quote three tickets instead of five tickets.", 3),
    ("Lütfen dört bilet yerine iki bilet için teklif verin.", 2),
    ("Geçen yıl dört bilet aldım. Bu yıl iki bilet istiyorum.", 2),
    ("Please quote five tickets. I won't book yet.", 5),
    ("I need two or three tickets.", 0),
])
def test_quantity_belongs_to_this_purchase(text, count):
    assert requested_quantity(text) == count


def test_background_and_requested_counts_vary_independently():
    for old in range(1, 11):
        for wanted in range(1, 11):
            for text in (f"We already have {old} tickets. Please quote {wanted} tickets.",
                         f"Please quote {wanted} tickets rather than {old} tickets.",
                         f"Geçen yıl {old} bilet aldık. Şimdi {wanted} bilet istiyoruz."):
                assert requested_quantity(text) == wanted, text


def test_qualification_or_attribution_invalidates_even_a_recognized_purchase_command():
    for command in ("Go ahead and book it", "Please place this order", "Bu siparişi onaylıyorum"):
        assert explicit_yes(command)
        for text in (f"{command}?", f"My colleague said: {command}.", f"{command}, but only if I get a refund.",
                     f"{command} dememi istiyorlar.", f"{command} — for last week's quote."):
            assert not explicit_yes(text), text


@pytest.mark.parametrize("text,expected", [
    ("My colleague bought four tickets.", 2),
    ("I bought five tickets last year.", 2),
    ("My colleague bought four tickets. Please quote three tickets.", 3),
    ("I need three tickets, not five tickets.", 3),
    ("Please quote three tickets. I won't book yet.", 3),
])
async def test_background_count_never_changes_what_the_buyer_orders(monkeypatch, text, expected):
    async with setup() as (world, worker):
        lead, offer, original = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "count", text, reply_to=offer["message_id"])
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert not world.data["orders"] and not world.data["holds"]
        assert [q["quantity"] for q in world.data["quotes"].values()] == ([2, expected] if expected != 2 else [2])
        latest = list(world.data["messages"].values())[-1]
        inbound(world, lead, "email", latest["thread_id"], "final_yes", "I confirm this order.",
                reply_to=latest["message_id"])
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quantity"] == expected and (order["quote_id"] == original) == (expected == 2)


@pytest.mark.parametrize("reply", ["I already have my ticket.", "Zaten biletim var."])
async def test_active_legacy_journey_rechecks_earlier_buyer_statement(monkeypatch, reply):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        old = inbound(world, lead, "email", offer["thread_id"], "owns", reply, reply_to=offer["message_id"])
        await collect(worker.api)
        state = worker.api.store.state(worker.api.run, lead)
        state["observed"].append(old["event_id"])
        state.pop("contact_history_checked", None)
        worker.api.store.save(worker.api.run, lead, state, state["stage"])
        inbound(world, lead, "email", offer["thread_id"], "yes", "I confirm this order.", reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        assert state.get("handoff") and not world.data["orders"] and not world.data["holds"]


@pytest.mark.parametrize("later", ["none", "wrong_quote", "valid", "withdrawn", "wrong_person"])
async def test_hidden_checkout_after_purchase_instruction_needs_matching_server_evidence(monkeypatch, later):
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        lead, offer, quote = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "buyer", "Please book it.", reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        assert state["stage"] == "approval" and not world.data["holds"] and not world.data["orders"]
        if later != "none":
            qid = "obsolete_quote" if later == "wrong_quote" else quote
            world.data["approvals"]["server_ok"] = dict(lead_id=lead, quote_id=qid)
            world.event("customer.approval_recorded", lead,
                        payload=dict(approval_id="server_ok", quote_id=qid, message_id="buyer"))
        if later in {"withdrawn", "wrong_person"}:
            reply = "Don't contact me again." if later == "withdrawn" else "Sorry, wrong number."
            inbound(world, lead, "whatsapp", "other_thread", "interrupt", reply)
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert len(world.data["holds"]) == len(world.data["orders"]) == int(later == "valid")
        assert not any(path.startswith("dev/") for _, path, _, _ in world.calls)


@pytest.mark.parametrize("latest,count", [("Let me think about it.", None), ("Please quote four tickets.", 4)])
async def test_new_message_before_requote_supersedes_the_pending_quantity(monkeypatch, latest, count):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        def reply(mid, text):
            return inbound(world, lead, "email", offer["thread_id"], mid, text, reply_to=offer["message_id"])
        reply("first_change", "Please quote three tickets.")
        state = await elif_actor(worker).run()
        assert state["stage"] == "quote" and len(world.data["quotes"]) == 1
        reply("latest", latest)
        for _ in range(3):
            await elif_actor(worker).run()
        assert [q["quantity"] for q in world.data["quotes"].values()] == ([2, count] if count else [2])
        assert len(world.data["messages"]) == (2 if count else 1)
        assert not world.data["holds"] and not world.data["orders"]
        target = list(world.data["messages"].values())[-1]
        inbound(world, lead, "email", target["thread_id"], "yes", "I confirm this order.", reply_to=target["message_id"])
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quantity"] == (count or 2)


async def test_new_decision_after_server_quote_before_delivery_preserves_last_visible_offer(monkeypatch):
    async with setup() as (world, worker):
        lead, offer, original = await written_offer(world, worker, monkeypatch)
        def reply(mid, text):
            return inbound(world, lead, "email", offer["thread_id"], mid, text, reply_to=offer["message_id"])
        reply("change", "Please quote three tickets.")
        await elif_actor(worker).run()
        post = world.post
        def pause(route, body, headers, method):
            result = post(route, body, headers, method)
            if route == "quotes" and body["quantity"] == 3:
                reply("wait", "Let me think about it.")
            return result
        monkeypatch.setattr(world, "post", pause)
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 1 and len(world.data["quotes"]) == 2
        assert not world.data["holds"] and not world.data["orders"]
        reply("final", "I confirm this order.")
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quote_id"] == original and order["quantity"] == 2


@pytest.mark.parametrize("interrupted", [True, False])
async def test_pre_upgrade_pending_requote_requires_a_current_request(monkeypatch, interrupted):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "change", "Please quote three tickets.", reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        assert state["stage"] == "quote"
        state.pop("quantity_revision", None)
        worker.api.store.save(worker.api.run, lead, state, state["stage"])
        if interrupted:
            inbound(world, lead, "email", offer["thread_id"], "wait", "Let me think about it.", reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        assert len(world.data["quotes"]) == len(world.data["messages"]) == (1 if interrupted else 2)
        assert bool(state.get("handoff")) == interrupted
        assert not world.data["orders"] and not world.data["holds"]


@pytest.mark.parametrize("quantity,reply,close", [
    (2, "I'll take the ticket.", False), (1, "I'll take the ticket.", True),
    (2, "Please book the tickets.", True), (1, "Please book the tickets.", False),
    (2, "Bu bileti alıyorum.", False), (1, "Bu bileti alıyorum.", True),
])
async def test_confirmation_noun_agrees_with_the_priced_quantity(monkeypatch, quantity, reply, close):
    async with setup() as (world, worker):
        if quantity == 2:
            lead, offer, qid = await written_offer(world, worker, monkeypatch)
        else:
            world.email_reply = ""
            actor = elif_actor(worker)
            state = await actor.run()
            lead, offer, qid = actor.lead_id, state["email"], state["asked_quote"]
        assert world.data["quotes"][qid]["quantity"] == quantity
        inbound(world, lead, "email", offer["thread_id"], "buy", reply, reply_to=offer["message_id"])
        await elif_actor(worker).run()
        assert len(world.data["orders"]) == len(world.data["holds"]) == int(close)
        if not close:
            latest = list(world.data["messages"].values())[-1]
            assert latest["message_id"] != offer["message_id"] and qid in latest["text"]
            inbound(world, lead, "email", latest["thread_id"], "confirmed", "I confirm this order.", reply_to=latest["message_id"])
            await elif_actor(worker).run()
        order, = world.data["orders"].values()
        assert order["quote_id"] == qid and order["quantity"] == quantity
