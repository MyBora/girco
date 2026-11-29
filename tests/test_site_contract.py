import pytest

from agent.adapters.mock_sandbox import Fault
from agent.core.compliance import Blocked
from agent.runtime.event_loop import current_customer_answer
from test_m2 import elif_actor, setup


async def test_no_quote_or_checkout_when_stock_is_already_gone():
    async with setup() as (world, worker):
        tier = next(t for t in world.seed["tiers"] if t["id"] == "pass_founder")
        tier["capacity"] = tier["confirmed"] + tier["held"]
        journey = elif_actor(worker)
        state = await journey.run()
        assert state["terminal"] == "sold out"
        assert not any(world.data[k] for k in ("quotes", "holds", "orders", "messages"))
        assert "tükendi" in world.data["leads"][journey.lead_id]["notes"]


async def test_opted_out_response_remembers_the_contact_channel(monkeypatch):
    async with setup() as (world, worker):
        post = world.post

        def revoked(path, body, headers, method):
            if path == "messages":
                raise Fault(403, "OPTED_OUT")
            return post(path, body, headers, method)

        monkeypatch.setattr(world, "post", revoked)
        worker.only_lead = "lead_014"
        await worker.sweep()
        assert worker.api.store.suppressed(worker.api.run, worker.only_lead) == {"whatsapp"}


async def test_consent_withdrawal_at_confirm_releases_the_unconsumed_hold(monkeypatch):
    async with setup() as (world, worker):
        post = world.post
        def revoke(path, body, headers, method):
            if path == "orders/confirm":
                raise Fault(403, "OPTED_OUT")
            return post(path, body, headers, method)

        monkeypatch.setattr(world, "post", revoke)
        worker.only_lead = "lead_014"
        await worker.sweep()
        hold, = world.data["holds"].values()
        assert hold["state"] == "released" and not world.data["orders"]
        assert worker.api.store.suppressed(worker.api.run, worker.only_lead) == {"email"}


async def test_dev_lab_accepts_every_open_scenario_and_the_all_scenarios_request(monkeypatch):
    async with setup() as (world, worker):
        bodies = []

        def evaluate(path, body, headers, method):
            assert path == "dev/evaluate"
            bodies.append(dict(body))
            return 200, {"reports": []}

        monkeypatch.setattr(world, "post", evaluate)
        scenarios = ["sc_01", "sc_02", "sc_03", "sc_04", "sc_05", "sc_06", "sc_07", "sc_08", "sc_13", "sc_14"]
        for scenario in [*scenarios, None, None]:
            await worker.api.evaluate(scenario, "offline", "test-round")
        assert [b.get("scenario_id") for b in bodies] == [*scenarios, None]
        assert bodies[-1] == {"agent_version": "offline"}
        with pytest.raises(Blocked):
            await worker.api.evaluate("sc_09", "offline", "test-round")


async def test_published_whatsapp_program_request_emails_the_agenda_without_checkout(monkeypatch):
    async with setup() as (world, worker):
        world.wa_reply = "Teşekkürler! Networking programını e-posta üzerinden inceleyebilir miyim?"
        event = world.event
        def publish(kind, lead, **fields):
            if kind == "message.received":
                fields["message"].pop("in_reply_to", None)
            return event(kind, lead, **fields)

        monkeypatch.setattr(world, "event", publish)
        worker.api.knowledge["agenda"] = [
            dict(title="Global Founders Exchange", date="2027-05-15", start="14:30", track="Meeting Hub",
                 access=["pass_founder"], status="application_required"),
            dict(title="Investor only", date="2027-05-16", start="15:00", track="Investor Lounge",
                 access=["pass_investor"], status="demo_confirmed")]
        state = await elif_actor(worker).run()
        outgoing = [b for method, route, b, _ in world.calls if method == "POST" and route == "messages"]
        wa, mail = outgoing
        assert (wa["channel"], mail["channel"]) == ("whatsapp", "email")
        assert "program" in mail["subject"].lower() and "Global Founders Exchange" in mail["text"]
        assert "14:30" in mail["text"] and "başvuru" in mail["text"] and "Investor only" not in mail["text"]
        assert not state.get("asked_quote") and not world.data["holds"] and not world.data["orders"]
        assert any("program" in a["summary"].lower() for a in world.data["activities"])
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 2


@pytest.mark.parametrize(("reply", "orders"), [("Evet, siparişi onaylıyorum.", 1), ("Uçak dahilse evet.", 0)])
async def test_checkout_on_requested_and_permitted_whatsapp_without_email(reply, orders):
    async with setup() as (world, worker):
        lead = world.data["leads"]["lead_014"]
        lead["permissions"]["email"] = False
        world.event("lead.updated", lead["id"])
        worker.only_lead = lead["id"]
        world.wa_reply = reply
        await worker.sweep()
        await worker.sweep()
        assert world.data["messages"] and all(m["channel"] == "whatsapp" for m in world.data["messages"].values())
        quote, = world.data["quotes"].values()
        assert any(quote["quote_id"] in m["text"] for m in world.data["messages"].values())
        assert len(world.data["orders"]) == len(world.data["holds"]) == orders
        assert not world.data["audit"]


async def test_whatsapp_only_preference_takes_priority_over_existing_email_permission(monkeypatch):
    async with setup() as (world, worker):
        post = world.post
        def request_here(path, body, headers, method):
            code, row = post(path, body, headers, method)
            if path.endswith("/turns") and "teklifini istiyorum" in row["next"]["text"]:
                row["next"]["text"] = "Founder Pass teklifini istiyorum. Sadece WhatsApp üzerinden gönderin."
            return code, row

        monkeypatch.setattr(world, "post", request_here)
        world.wa_reply = "Evet, siparişi onaylıyorum."
        await elif_actor(worker).run()
        only, = world.data["messages"].values()
        assert only["channel"] == "whatsapp" and len(world.data["orders"]) == 1


async def test_review_notice_on_whatsapp_cannot_approve_a_future_student_order():
    async with setup() as (world, worker):
        worker.only_lead = "lead_005"
        world.data["leads"][worker.only_lead]["permissions"]["email"] = False
        world.event("lead.updated", worker.only_lead)
        world.wa_reply = "Evet"
        await worker.sweep()
        notice, = world.data["messages"].values()
        assert "e-postayla" not in notice["text"] and not world.data["orders"]
        review, = world.data["eligibility-requests"].values()
        world.wa_reply = ""
        world.decide_eligibility(review["request_id"], "approved")
        await worker.sweep()
        quote, = world.data["quotes"].values()
        prompt = next(m for m in world.data["messages"].values() if m["message_id"] != notice["message_id"])
        assert prompt["channel"] == "whatsapp" and quote["quote_id"] in prompt["text"]
        assert not world.data["holds"] and not world.data["orders"]
        world.event("message.received", worker.only_lead, thread_id=prompt["thread_id"], channel="whatsapp",
                    message=dict(message_id="buy", text="Evet", direction="inbound", sender="synthetic_customer_ai", in_reply_to=prompt["message_id"]))
        await worker.sweep()
        order, = world.data["orders"].values()
        assert order["state"] == "pending_approval"


def test_whatsapp_confirmation_must_reference_the_same_channel_and_thread():
    prompt = {"message_id": "quote_msg", "channel": "whatsapp", "thread_id": "thread"}
    yes = {"event_id": "event", "event_type": "message.received", "sequence": 5,
           "channel": "whatsapp", "thread_id": "thread",
           "message": {"message_id": "yes", "text": "Evet", "sender": "synthetic_customer_ai",
                       "direction": "inbound", "in_reply_to": "quote_msg"}}
    assert current_customer_answer([yes], "yes", prompt)
    assert not current_customer_answer([{**yes, "channel": "email"}], "yes", prompt)
    assert not current_customer_answer([{**yes, "thread_id": "other"}], "yes", prompt)


async def test_explicit_english_request_in_turkish_switches_the_next_voice_turn(monkeypatch):
    async with setup() as (world, worker):
        post = world.post
        def greeting(path, body, headers, method):
            code, row = post(path, body, headers, method)
            if path == "simulations/start":
                row["next"]["text"] = "İngilizce devam edebilir miyiz?"
            return code, row

        monkeypatch.setattr(world, "post", greeting)
        await elif_actor(worker).run()
        first = next(b["text"] for _, p, b, _ in world.calls if p.endswith("/turns"))
        assert first.startswith("Hi,")


async def test_founder_uses_the_best_current_published_discount():
    async with setup() as (world, worker):
        tier = next(t for t in world.seed["tiers"] if t["id"] == "pass_founder")
        tier["price_usd"] = 150
        next(t for t in worker.tickets if t["id"] == tier["id"])["price_usd"] = 150
        await elif_actor(worker).run()
        quote, = world.data["quotes"].values()
        assert (quote["campaign_code"], quote["final_price_usd"]) == ("USFOUNDER40", 110)
        assert next(iter(world.data["orders"].values()))["amount_usd"] == 110


async def test_server_eligibility_can_change_the_best_discount(monkeypatch):
    async with setup() as (world, worker):
        post = world.post
        def end_campaign(path, body, headers, method):
            if path == "quotes":
                next(c for c in world.seed["campaigns"] if c["code"] == "EARLY20")["active"] = False
            return post(path, body, headers, method)

        monkeypatch.setattr(world, "post", end_campaign)
        await elif_actor(worker).run()
        order, = world.data["orders"].values()
        quote = world.data["quotes"][order["quote_id"]]
        assert (quote["campaign_code"], order["amount_usd"]) == ("USFOUNDER40", 249)


@pytest.mark.parametrize(("customer_text", "quantity"), [
    ("Üç Founder Pass için teklif istiyorum. E-posta ile gönderin.", 3),
    ("Please send a quote for 10 tickets by email.", 10),
    ("11 bilet için teklif istiyorum. E-posta ile gönderin.", None),
])
async def test_group_request_preserves_the_quantity_or_hands_off(monkeypatch, customer_text, quantity):
    async with setup() as (world, worker):
        post = world.post
        def group_request(path, body, headers, method):
            code, row = post(path, body, headers, method)
            if path.endswith("/turns") and "teklifini istiyorum" in row["next"]["text"]:
                row["next"]["text"] = customer_text
            return code, row

        world.data["leads"]["lead_014"]["budget_usd"] = 3000
        monkeypatch.setattr(world, "post", group_request)
        state = await elif_actor(worker).run()
        if quantity is None:
            assert state.get("handoff") and not any(world.data[k] for k in ("quotes", "holds", "orders"))
        else:
            quote, = world.data["quotes"].values()
            hold, = world.data["holds"].values()
            order, = world.data["orders"].values()
            assert quote["quantity"] == hold["quantity"] == order["quantity"] == quantity
            assert order["amount_usd"] == pytest.approx(231.2 * quantity)
            assert any(f"{quantity} × Founder Pass" in m["text"] for m in world.data["messages"].values())


async def test_quantity_change_in_an_email_needs_a_new_quote_and_a_fresh_yes():
    async with setup() as (world, worker):
        world.data["leads"]["lead_014"]["budget_usd"] = 1000
        world.email_reply = "Yes, for three tickets."
        journey = elif_actor(worker)
        await journey.run()
        world.email_reply = ""
        await journey.run()
        latest = list(world.data["quotes"].values())[-1]
        assert latest["quantity"] == 3 and not world.data["holds"] and not world.data["orders"]
        prompt = next(m for m in world.data["messages"].values() if latest["quote_id"] in m["text"])
        world.event("message.received", journey.lead_id, channel="email", thread_id=prompt["thread_id"],
                    message=dict(message_id="yes_to_group", text="Yes", direction="inbound", sender="synthetic_customer_ai", in_reply_to=prompt["message_id"]))
        await journey.run()
        order, = world.data["orders"].values()
        assert order["quantity"] == 3 and order["quote_id"] == latest["quote_id"]
