"""Offline probes for permission, commercial intent, delivery and price boundaries."""
from datetime import timedelta
from decimal import Decimal
from itertools import product
import json

import pytest

from agent.adapters.llm import Observation
from agent.core.acceptance import asks_ticket_price, explicit_yes, opt_out
from agent.core.offers import requested_quantity, stated_budget
from agent.runtime.actor import bootstrap
from agent.runtime.event_loop import collect, message_event, suppressions
from agent.runtime.store import Store
from agent.runtime.worker import Worker
from test_m2 import elif_actor, setup
from test_track_b_checkout import inbound, written_offer


@pytest.mark.parametrize("text,expected", [
    ("Please take me off your mailing list.", "email"),
    ("Please remove my email address from your list.", "email"),
    ("I no longer want to receive emails.", "email"),
    ("Artık e-posta almak istemiyorum.", "email"),
    ("Please take me off your contact list.", "all"),
    ("Please stop by our booth.", None),
    ("Can I stop by the venue before the event?", None),
    ("Can I stop by your booth? Stop contacting me.", "all"),
    ("Stop.", "all"),
    ("I want to stop receiving emails.", "email"),
])
def test_withdrawal_vs_ordinary_conversation(text, expected):
    assert opt_out(text, "whatsapp") == expected


@pytest.mark.parametrize("text,expected", [
    ("Can you tell me the ticket price?", True),
    ("What is the total price?", True),
    ("How much would the ticket cost?", True),
    ("Bilet fiyatını öğrenebilir miyim?", True),
    ("Fiyat ne kadar? İngilizce lütfen.", True),
    ("How much is the ticket? In Turkish please.", True),
    ("What is the total price of the hotel?", False),
    ("How much is it? I am only asking for information.", False),
    ("How much is it? Please do not contact me.", False),
    ("How much is it? Only if you can guarantee a meeting.", False),
])
def test_direct_price_vs_different_requests(text, expected):
    assert asks_ticket_price(text) is expected


@pytest.mark.parametrize("text,count", [
    ("I'd need up to four tickets.", 0), ("I need at least two tickets.", 0),
    ("Yaklaşık üç bilet için teklif istiyorum.", 0), ("En fazla 4 bilet.", 0),
    ("At most 4 tickets.", 0), ("Roughly three tickets.", 0),
    ("About the event: please quote three tickets.", 3),
    ("I have up to four days off. Please quote two tickets.", 2),
])
def test_quantity_bound_is_not_an_order_count(text, count):
    assert requested_quantity(text) == count


@pytest.mark.parametrize("text,cap", [
    ("My total budget is $180. Is the hotel included?", "180"),
    ("Bütçem 180 USD. Otel dahil mi?", "180"),
    ("My total budget is $180.50. How much is the ticket?", "180.50"),
    ("My budget is $180 per person. How much is the ticket?", None),
    ("My budget is $180 if the hotel is included.", None),
    ("My budget is $180. Per person.", None),
    ("My budget is $180. Actually my budget is $250.", None),
    ("Is my budget $180?", None),
])
def test_separate_question_preserves_only_a_declared_total(text, cap):
    assert stated_budget(text) == (Decimal(cap) if cap else None)


@pytest.mark.parametrize("whatsapp,email,revoked", list(product((False, True), repeat=3)))
async def test_written_only_first_contact_and_quiet_restart(whatsapp, email, revoked):
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        lid = "lead_014"
        world.data["leads"][lid]["permissions"].update(voice=False, whatsapp=whatsapp, email=email)
        world.email_reply = world.wa_reply = ""
        if revoked:
            world.event("consent.revoked", lid, payload={"scope": "voice"})
        worker = Worker(worker.api, worker.model, await bootstrap(worker.api), only_lead=lid)
        await worker.sweep()
        await worker.sweep()
        route = "whatsapp" if whatsapp else "email" if email else None
        assert [m["channel"] for m in world.data["messages"].values()] == ([route] if route and not revoked else [])
        assert not world.data["sessions"] and not world.data["audit"] and not world.data["quotes"]


@pytest.mark.parametrize("channel", ["whatsapp", "email"])
async def test_written_invite_price_then_separate_yes_closes_once(channel):
    async with setup() as (world, worker):
        lid = "lead_014"
        perms = world.data["leads"][lid]["permissions"]
        perms.update(voice=False, whatsapp=channel == "whatsapp", email=channel == "email")
        world.wa_reply = world.email_reply = ""
        worker = Worker(worker.api, worker.model, await bootstrap(worker.api), helper=True, only_lead=lid)
        await worker.sweep()
        welcome, = world.data["messages"].values()
        thread = welcome["thread_id"]
        inbound(world, lid, channel, thread, "price", "Can you tell me the ticket price?", reply_to=welcome["message_id"])
        await worker.sweep()
        _, offer = world.data["messages"].values()
        assert offer["thread_id"] == thread and "231.20 USD" in offer["text"] and "confirm" in offer["text"].lower()
        assert not world.data["holds"] and not world.data["orders"]
        inbound(world, lid, channel, thread, "purchase", "Yes, I confirm this order.", reply_to=offer["message_id"])
        await worker.sweep()
        await worker.sweep()
        assert len(world.data["orders"]) == len(world.data["holds"]) == 1
        assert not world.data["sessions"] and not world.data["audit"]


@pytest.mark.parametrize("question,closing", [
    ("Fiyat ne kadar? İngilizce lütfen.", "confirm"),
    ("How much is it? In Turkish please.", "onay"),
])
async def test_wa_price_uses_requested_reply_language(question, closing):
    async with setup() as (world, worker):
        world.wa_reply = question
        await elif_actor(worker).run()
        priced = [m for m in world.data["messages"].values() if "231.20 USD" in m["text"]]
        assert len(priced) == 1 and closing in priced[0]["text"].lower()
        assert not world.data["orders"] and not world.data["holds"]


@pytest.mark.parametrize("seq", ["older", "newer", "duplicate", "expired"])
async def test_reordered_checkout_and_old_yes(monkeypatch, seq):
    async with setup() as (world, worker):
        lid, offer, _ = await written_offer(world, worker, monkeypatch)
        def respond(mid, text):
            return inbound(world, lid, "email", offer["thread_id"], mid, text, reply_to=offer["message_id"])
        if seq == "older":
            respond("wait", "Let me think about it.")
        yes = respond("order", "I confirm this order.")
        if seq == "newer":
            respond("wait", "Let me think about it.")
        elif seq == "duplicate":
            world.data["events"].append(dict(yes))
        elif seq == "expired":
            world.data["now"] = (world.now + timedelta(days=3)).isoformat()
        if seq in {"newer", "older"}:
            # Transport arrival order differs from the server sequence.
            events = world.data["events"]
            events[-2], events[-1] = events[-1], events[-2]
        await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert len(world.data["orders"]) == int(seq in {"older", "duplicate"})
        assert not world.data["audit"]


@pytest.mark.parametrize("reply", ["Yes, if you include a hotel.", "Yes to the agenda only.",
                                    "He said 'I confirm'.", "Evet ama önce ortağım onaylamalı.",
                                    "Could you confirm this order?", "I might take it."])
def test_other_speech_acts_cannot_authorize_an_order(reply):
    assert not explicit_yes(reply)


@pytest.mark.parametrize("text,deliver", [
    ("Email me the quote. I will buy only if my team approves.", True),
    ("Email me the quote only if you can guarantee a meeting.", False),
])
async def test_purchase_conditions_and_quote_conditions_are_distinct(text, deliver):
    async with setup() as (world, worker):
        world.wa_reply = text
        world.email_reply = ""
        await elif_actor(worker).run()
        assert any(m["channel"] == "email" and "231.20 USD" in m["text"]
                   for m in world.data["messages"].values()) == deliver
        assert not world.data["orders"] and not world.data["holds"]


@pytest.mark.parametrize("request_text", ["Please send me a quote via WhatsApp.",
                                         "Founder Pass teklifini istiyorum. WhatsApp üzerinden gönderin."])
async def test_explicit_voice_request_gets_price_on_requested_channel(monkeypatch, request_text):
    async with setup() as (world, worker):
        post = world.post
        def respond(route, body, headers, method):
            status, result = post(route, body, headers, method)
            if route.endswith("/turns") and "teklifini istiyorum" in result["next"]["text"]:
                result["next"]["text"] = request_text
            return status, result
        monkeypatch.setattr(world, "post", respond)
        world.wa_reply = ""
        await elif_actor(worker).run()
        msg, = world.data["messages"].values()
        assert msg["channel"] == "whatsapp" and "231.20 USD" in msg["text"]
        assert not world.data["orders"]


@pytest.mark.parametrize("event_for", ["offer", "unrelated", "delivered_later"])
async def test_failed_offer_routes_to_review_once_unless_delivery_is_verified(monkeypatch, event_for):
    async with setup() as (world, worker):
        post = world.post
        def simulate(route, body, headers, method):
            code, result = post(route, body, headers, method)
            if route == "messages" and body["channel"] == "email":
                event = world.data["events"][-1]
                assert event["event_type"] == "message.delivered"
                event.update(event_type="message.failed")
                if event_for == "unrelated":
                    event.update(message_id="another_message")
                if event_for == "delivered_later":
                    world.event("message.delivered", result["lead_id"], channel="email",
                                thread_id=result["thread_id"], message_id=result["message_id"])
            return code, result
        monkeypatch.setattr(world, "post", simulate)
        world.email_reply = ""
        await elif_actor(worker).run()
        state = await elif_actor(worker).run()
        followups = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
        assert bool(state.get("handoff")) == (event_for == "offer")
        assert len(followups) == int(event_for == "offer")
        assert len(world.data["messages"]) == 2 and not world.data["orders"]


@pytest.mark.parametrize("text", ["Are tickets delivered by email?", "Will the venue have email support?"])
async def test_model_channel_guess_without_a_request_cannot_send_email(monkeypatch, text):
    async with setup() as (world, worker):
        world.wa_reply = text
        observe = worker.model.observe
        async def misclassify(words, channel, lang, act):
            if words == text:
                return Observation(intent="channel", channel="email", language="en", suppression="none")
            return await observe(words, channel, lang, act)
        monkeypatch.setattr(worker.model, "observe", misclassify)
        await elif_actor(worker).run()
        assert [m["channel"] for m in world.data["messages"].values()] == ["whatsapp"]
        assert not world.data["holds"] and not world.data["orders"]


@pytest.mark.parametrize("corruption", ["thread", "missing_text", "wrong_text_type"])
async def test_one_bad_message_does_not_prevent_another_leads_withdrawal(monkeypatch, corruption):
    async with setup() as (world, worker):
        lid, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lid, "email", offer["thread_id"], "first", "Yes", reply_to=offer["message_id"])
        bad = {"message_id": "bad", "text": "Yes", "sender": "synthetic_customer_ai", "direction": "inbound"}
        if corruption == "thread":
            bad["thread_id"] = "another_thread"
        else:
            bad["text"] = None if corruption == "missing_text" else ["Yes"]
        world.event("message.received", lid, thread_id=offer["thread_id"], channel="email",
                    payload={"thread_id": bad["thread_id"]} if corruption == "thread" else {}, message=bad)
        world.event("consent.revoked", "second_lead", payload={"scope": "email"})
        state = await elif_actor(worker).run()
        assert state.get("handoff") and not world.data["orders"] and not world.data["holds"]
        assert worker.api.store.suppressed(worker.api.run, "second_lead") == {"email"}


async def test_voice_only_does_discovery_but_never_uses_a_written_channel():
    async with setup() as (world, worker):
        lid = "lead_014"
        world.data["leads"][lid]["permissions"].update(voice=True, whatsapp=False, email=False)
        worker = Worker(worker.api, worker.model, await bootstrap(worker.api), only_lead=lid)
        await worker.sweep()
        session, = world.data["sessions"].values()
        assert not session["active"] and session["turns"] > 0
        assert not world.data["messages"] and not world.data["quotes"] and not world.data["audit"]


@pytest.mark.parametrize("order", [False, True])
async def test_new_withdrawal_phrasing_survives_restart_before_checkout(monkeypatch, order):
    async with setup() as (world, worker):
        lid, offer, _ = await written_offer(world, worker, monkeypatch)
        if order:
            inbound(world, lid, "email", offer["thread_id"], "yes", "I confirm", reply_to=offer["message_id"])
        inbound(world, lid, "whatsapp", "wa", "unsub", "Please take me off your mailing list.")
        await collect(worker.api)
        await elif_actor(worker).run()
        assert worker.api.store.suppressed(worker.api.run, lid) == {"email"}
        assert not world.data["holds"] and not world.data["orders"] and not world.data["audit"]


def test_schema_upgrade_applies_missed_withdrawals_to_saved_leads(tmp_path):
    path = tmp_path / "worker.sqlite"
    db = Store(path)
    with db.db:
        db.db.execute("PRAGMA user_version=7")
        event = '{"event_type":"message.received","channel":"whatsapp","message":{"text":"Please take me off your mailing list."}}'
        db.db.execute("INSERT INTO events VALUES (?,?,?,?,?)", ("run", "id", "lead", "message.received", event))
    db.close()
    db = Store(path)
    try:
        assert db.suppressed("run", "lead") == {"email"}
    finally:
        db.close()


@pytest.mark.parametrize("text,expected", [
    ("Do not contact me by email. WhatsApp is fine.", "email"),
    ("Don't contact me on WhatsApp. Please email me instead.", "whatsapp"),
    ("Please unsubscribe me from your emails.", "email"),
    ("Take me off your mailing list. Stop.", "all"),
    ("Don't contact me by email or phone.", "all"),
    ("Take me off your mailing list. Do not contact me again.", "all"),
    ("Can I stop by the registration desk first?", None),
])
def test_independent_channel_and_contact_wording(text, expected):
    assert opt_out(text, "email") == expected


def test_unroutable_withdrawal_is_still_obeyed():
    event = message_event(dict(event_type="message.received", thread_id="a", payload=dict(
        thread_id="b", message_id="msg", text="Do not contact me again.")))
    assert event.get("invalid_message") and suppressions([event]) == {"all"}


@pytest.mark.parametrize("previous", ["untouched", "opted_out", "booked", "contacted"])
def test_upgrade_only_reopens_an_untouched_eligible_card(tmp_path, previous):
    path = tmp_path / "old.sqlite"
    db = Store(path)
    state = {"stage": "stopped", "terminal": "ineligible for this journey", "turns": 0, "touches": 0}
    profile = {"deal_stage": "booked" if previous == "booked" else "interested",
               "permissions": {"voice": False, "whatsapp": True, "email": False, "opted_out_all": False}}
    with db.db:
        db.db.execute("PRAGMA user_version=7")
        db.db.execute("INSERT INTO crm_profiles VALUES(?,?,?,?)", ("r", "l", profile["deal_stage"], json.dumps(profile)))
        db.save("r", "l", state, "stopped")
        if previous == "opted_out":
            db.suppress("r", "l", "voice")
        if previous == "contacted":
            db.db.execute("INSERT INTO events VALUES(?,?,?,?,?)", ("r", "x", "l", "message.queued",
                          json.dumps({"event_type": "message.queued", "message_id": "first"})))
    db.close()
    db = Store(path)
    try:
        assert db.state("r", "l")["stage"] == ("start" if previous == "untouched" else "stopped")
    finally:
        db.close()


@pytest.mark.parametrize("change", ["old_request", "newer_pause"])
async def test_written_price_request_expires_or_is_replaced_before_dispatch(change):
    async with setup() as (world, worker):
        lid = "lead_014"
        world.data["leads"][lid]["permissions"]["voice"] = False
        world.wa_reply = ""
        worker = Worker(worker.api, worker.model, await bootstrap(worker.api), only_lead=lid)
        await worker.sweep()
        welcome, = world.data["messages"].values()
        inbound(world, lid, "whatsapp", welcome["thread_id"], "price", "What is the ticket price?",
                reply_to=welcome["message_id"])
        if change == "old_request":
            world.data["now"] = (world.now + timedelta(days=2)).isoformat()
        else:
            inbound(world, lid, "whatsapp", welcome["thread_id"], "wait", "Let me think about it.", reply_to=welcome["message_id"])
        await worker.sweep()
        assert len(world.data["messages"]) == 1 and not world.data["quotes"] and not world.data["holds"]


@pytest.mark.parametrize("text", ["My total budget is $180. Can you send me a quote?",
                                  "Bütçem 180 USD. Uçak bilete dahil mi?"])
async def test_customer_cap_with_question_is_enforced_in_the_journey(monkeypatch, text):
    async with setup() as (world, worker):
        post = world.post
        def respond(route, body, headers, method):
            status, result = post(route, body, headers, method)
            if route == "simulations/start":
                result["next"]["text"] = text
            return status, result
        monkeypatch.setattr(world, "post", respond)
        state = await elif_actor(worker).run()
        assert Decimal(state["budget_evidence"]["amount"]) == 180
        assert not any("231.20" in m["text"] for m in world.data["messages"].values())
        assert not world.data["holds"] and not world.data["orders"]
