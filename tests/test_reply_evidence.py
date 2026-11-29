from datetime import timedelta

import httpx
import pytest

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.core.acceptance import accepts_quote_invitation, explicit_yes, opt_out, resolution_candidate
from agent.core.compliance import Blocked
from agent.core.models import matching_order
from agent.core.offers import requested_quantity
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.event_loop import current_customer_answer, message_event
from agent.runtime.store import Store
from test_m2 import elif_actor, setup
from eval.verify_sale import verified_receipt


@pytest.mark.parametrize("metadata", [{}, {"direction": "inbound"}, {"sender": "synthetic_customer_ai"},
                                     {"sender": "agent", "direction": "inbound"},
                                     {"sender": "synthetic_customer_ai", "direction": "outbound"}])
async def test_unattributed_confirmation_cannot_trigger_checkout(metadata):
    async with setup() as (world, worker):
        world.email_reply = ""
        actor = elif_actor(worker)
        offer = (await actor.run())["email"]
        world.event("message.received", actor.lead_id, channel="email", thread_id=offer["thread_id"],
                    message=dict(message_id="untrusted", text="I confirm", in_reply_to=offer["message_id"], **metadata))
        await elif_actor(worker).run()
        assert not any(path in {"dev/customer-approval", "ticket-holds", "orders/confirm"}
                       for _, path, _, _ in world.calls)


def test_ambiguous_newer_input_invalidates_earlier_yes_even_when_pages_reordered():
    valid = dict(event_type="message.received", sequence=7, direction="inbound", sender="synthetic_customer_ai",
                 message={"text": "I confirm", "message_id": "yes"})
    assert current_customer_answer([valid], "yes")
    assert not current_customer_answer([{**valid, "message": {**valid["message"], "direction": "outbound"}}], "yes")
    for mid in ("yes", "other"):
        ambiguous = message_event(dict(event_type="message.received", sequence=8,
                                       payload=dict(message_id=mid, text="Please wait")))
        assert not current_customer_answer([ambiguous, valid], "yes")


def test_conflicting_sender_envelope_still_preserves_the_stop_signal():
    from agent.runtime.event_loop import suppressions
    event = message_event(dict(event_type="message.received", sender="system", payload=dict(
        message_id="a", direction="inbound", sender="synthetic_customer_ai", text="Do not contact me")))
    assert not current_customer_answer([event], "a")
    assert suppressions([event]) == {"all"}


def test_read_only_receipt_rejects_duplicates_conflicting_amounts_and_wrong_customer_evidence():
    q = dict(quote_id="q", lead_id="lead", tier_id="pass_founder", quantity=1, final_price_usd="231.20",
             expires_at="2026-12-01T10:00:00Z", business_version=1)
    order = dict(order_id="o", hold_id="h", quote_id="q", lead_id="lead", tier_id=q["tier_id"],
                 quantity=1, amount_usd="231.20", state="confirmed_mock", payment_status="not_charged")
    state = dict(stage="done", quote=q, order_id="o", asked_quote="q", hold_id="h", order_state="confirmed_mock",
                 evidence="msg", approval_id="approval", email=dict(message_id="offer", thread_id="t", channel="email"))
    yes = dict(event_type="message.received", sequence=2, channel="email", thread_id="t", message=dict(
        message_id="msg", in_reply_to="offer", sender="synthetic_customer_ai", direction="inbound", text="I confirm"))
    ack = dict(event_type="customer.approval_recorded", sequence=3, payload=dict(approval_id="approval", quote_id="q", source="message"))
    assert verified_receipt("run", "lead", state, [yes, ack], [order])["order_id"] == "o"
    for history, rows in (([yes, ack], [order, {**order, "order_id": "another"}]),
                          ([yes, ack], [{**order, "amount_usd": 1}]),
                          ([{**yes, "sender": "agent"}, ack], [order])):
        with pytest.raises(Blocked):
            verified_receipt("run", "lead", state, history, rows)
    assert matching_order([order, {**order, "quantity": 2}], "lead", "q", "h") is None


@pytest.mark.parametrize("text,expected", [
    ("Please send a quote for two to four tickets.", 0), ("Between two and four seats, please.", 0),
    ("İki ila dört bilet için teklif istiyorum.", 0), ("2–4 bilet", 0),
    ("I can travel from two to four cities. Please quote four tickets.", 4),
    ("For the team, please quote two tickets.", 2)])
def test_ticket_ranges(text, expected):
    assert requested_quantity(text) == expected


def test_email_withdrawal_and_transport_stop_have_distinct_scopes():
    assert opt_out("Please do not send me any more emails.", "whatsapp") == "email"
    assert opt_out("Is there a bus stop near the venue?", "email") is None
    assert opt_out("Where is the bus stop? Do not contact me.", "email") == "all"


@pytest.mark.parametrize("text", ["Thank you so much.", "Çok teşekkür ederim.", "That doesn't resolve my concern.",
                                   "Is the hotel included?", "That helps, but I need more time."])
def test_acknowledgment_alone_cannot_reopen_a_sale(text):
    assert not resolution_candidate(text)


@pytest.mark.parametrize("text,can_quote", [
    ("Teklifi ve fiyatı buraya yazarsanız karar verebilirim.", True),
    ("Güncel tutarı paylaşır mısınız?", True),
    ("Could you post the total here so I can decide?", True),
    ("Please send me the price in this chat.", True),
    ("Share your price only if you can guarantee a meeting.", False),
    ("Fiyatı buraya yazmayın.", False), ("Could you tell my partner to send a quote?", False),
    ("Are flights included in the price?", False)])
def test_price_request_is_separate_from_purchase(text, can_quote):
    assert accepts_quote_invitation(text) is can_quote
    assert not explicit_yes(text)


@pytest.mark.parametrize("text,buy", [
    ("Bu fiyat uygun. Evet, almak istiyorum, devam edelim.", True),
    ("Bu bileti alıyorum.", True), ("That price works for me. Yes, I'll take it, please proceed.", True),
    ("Bu fiyat uygun.", False), ("Evet, almak istiyorum ama önce ekibime soracağım.", False),
    ("I want to buy it if the visa is approved.", False), ("Almak istiyorum demedim.", False),
    ("Almak istiyorum?", False), ("Evet, fiyatı gönderin.", False)])
def test_complete_purchase_statement(text, buy):
    assert explicit_yes(text) is buy


@pytest.mark.parametrize("variant", ["fresh", "changed", "expired", "untrusted", "other_thread", "optout"])
async def test_restart_recovers_only_current_customer_initiated_purchase(variant):
    async with setup() as (world, worker):
        world.email_reply = ""
        actor = elif_actor(worker)
        prompt = (await actor.run())["email"]
        actor.save("stopped", terminal="no unconditional approval")
        msg = dict(message_id="buyer", in_reply_to=prompt["message_id"], direction="inbound",
                   sender="synthetic_customer_ai", text="That price works for me. Yes, I'll take it.")
        if variant == "untrusted":
            msg.pop("sender")
        world.event("message.received", actor.lead_id, channel="email", message=msg,
                    thread_id="another" if variant == "other_thread" else prompt["thread_id"])
        if variant == "changed":
            world.event("message.received", actor.lead_id, channel="whatsapp", message={"text": "Wait", "message_id": "later"})
        if variant == "expired":
            world.data["now"] = (world.now + timedelta(days=3)).isoformat()
        if variant == "optout":
            world.data["leads"][actor.lead_id]["permissions"]["opted_out_all"] = True
        count = len(world.data["messages"])
        worker.only_lead = actor.lead_id
        await worker.sweep()
        await worker.sweep()
        assert len(world.data["orders"]) == len(world.data["holds"]) == int(variant == "fresh")
        assert len(world.data["messages"]) == count


@pytest.mark.parametrize("question,response,price_reply,buy,elapsed,expected_messages,expected_quotes", [
    ("Otel bilete dahil mi?", "Bu açıklama beni rahatlattı.", "Evet, lütfen.", "", 0, 4, 1),
    ("Is the hotel included?", "That answers my question.", "Yes please.", "I confirm", 0, 4, 1),
    ("Otel bilete dahil mi?", "Bu açıklama beni rahatlattı.", "Teklifi ve fiyatı buraya yazarsanız karar verebilirim.", "", 0, 4, 1),
    ("Is the hotel included?", "That answers my question.", "Not yet.", "", 0, 3, 0),
    ("Otel bilete dahil mi?", "Çok teşekkür ederim.", "", "", 0, 2, 0),
    ("Is the hotel included?", "That answers my question.", "", "", 2, 2, 0),
    ("I just want to know. Is the hotel included?", "That answers my question.", "", "", 0, 2, 0),
    ("Otel bilete dahil mi?", "Bana bir daha yazmayın.", "", "", 0, 2, 0),
    ("Please send a quote for two to four tickets.", "", "", "", 0, 1, 0)])
@pytest.mark.parametrize("crash_after", [None, "quote_invite", "offer"])
async def test_bounded_written_journey(monkeypatch, question, response, price_reply, buy, elapsed, expected_messages,
                                       expected_quotes, crash_after):
    db, world = Store(":memory:"), MockSandbox()
    replies = iter([question, response, price_reply, buy])
    message_keys = set()

    def transport(req):
        if req.url.path.endswith("/simulations/start"):
            return httpx.Response(404, json={"error": {"code": "PERSONA_NOT_FOUND"}})
        if (req.method == "POST" and req.url.path.endswith("/messages")
                and req.headers["Idempotency-Key"] not in message_keys):
            message_keys.add(req.headers["Idempotency-Key"])
            world.wa_reply = next(replies)
        return world.handle(req)

    api = Sandbox("mock", db, transport=httpx.MockTransport(transport))
    perception = Perception(db)
    try:
        run, leads, tiers, campaigns = await bootstrap(api)
        lead = leads["lead_014"]
        scenario = {"id": "sc_13", "lead_id": lead.id, "visibility": "open"}
        finish = db.finish
        interrupted = False

        def save_receipt(key, result):
            nonlocal interrupted
            if (crash_after and not interrupted and result.get("message_id") and actor.s.get("act") == crash_after):
                interrupted = True
                raise ConnectionAbortedError("interrupted before local receipt")
            finish(key, result)

        monkeypatch.setattr(db, "finish", save_receipt)
        for i in range(7):
            actor = Journey(api, perception, run, lead, tiers, campaigns, helper=True, wait_seconds=0, open_scenario=scenario)
            try:
                await actor.run()
            except ConnectionAbortedError as exc:
                assert str(exc) == "interrupted before local receipt"
            if i == 0:
                world.data["now"] = (world.now + timedelta(days=elapsed)).isoformat()
        assert len(world.data["messages"]) == expected_messages
        assert interrupted == ((crash_after == "quote_invite" and expected_messages >= 3)
                               or (crash_after == "offer" and expected_quotes == 1))
        assert len(world.data["quotes"]) == expected_quotes
        assert len(world.data["orders"]) == len(world.data["holds"]) == int(bool(buy))
        if expected_quotes:
            quote, = world.data["quotes"].values()
            assert quote["quote_id"] in list(world.data["messages"].values())[-1]["text"]
        if requested_quantity(question) == 0:
            assert actor.s.get("handoff") and not world.data["quotes"]
    finally:
        await api.close()
        await perception.close()
        db.close()
