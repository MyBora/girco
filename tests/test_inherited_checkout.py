from datetime import timedelta

import pytest

from agent.adapters.llm import Perception
from agent.adapters.sandbox import Sandbox
from agent.core.channels import message
from agent.core.models import Quote
from agent.runtime.actor import bootstrap
from agent.runtime.crm_view import render
from agent.runtime.store import Store
from agent.runtime.worker import Worker
from test_m2 import setup


BUYER = "lead_014"
APPROVED = {"approved", "read", "hosted_approval", "large_run", "late_hold", "written_only", "student_approved"}


def prior_checkout(world, outcome):
    qid, hid = "prior_quote", "prior_hold"
    expiry = (world.now + timedelta(minutes=10)).isoformat()
    quote = dict(quote_id=qid, lead_id=BUYER, tier_id="pass_founder", quantity=1,
                 final_price_usd=231.2, campaign_code="EARLY20", expires_at=expiry, business_version=1)
    if outcome in {"student_approved", "student_pending"}:
        world.data["leads"][BUYER].update(segment="student", interested_tier="pass_student")
        quote.update(tier_id="pass_student", final_price_usd=89.0, campaign_code=None)
        world.data["eligibility-requests"]["application"] = dict(request_id="application", kind="eligibility",
            lead_id=BUYER, tier_id="pass_student", state="approved" if outcome == "student_approved" else "requested")
    world.data["quotes"][qid] = quote
    hold = dict(hold_id=hid, quote_id=qid, lead_id=BUYER, tier_id=quote["tier_id"],
                quantity=1, expires_at=expiry, state="active")
    world.data["holds"][hid] = hold
    world.event("quote.created", BUYER, quote_id=qid)
    world.event("ticket_hold.created", BUYER, hold_id=hid)
    price = message("offer", "en", Quote.model_validate(quote), copy_version=4)
    world.data["messages"]["offer"] = dict(message_id="offer", channel="email", thread_id="t",
        lead_id=BUYER, text=price, direction="outbound", status="delivered")
    world.event("message.queued", BUYER, channel="email", thread_id="t", message_id="offer")
    world.event("message.delivered", BUYER, channel="email", thread_id="t", message_id="offer")
    world.event("message.received", BUYER, channel="email", thread_id="t", message=dict(
        direction="inbound", sender="synthetic_customer_ai", message_id="yes", in_reply_to="offer",
        text="Please place this order."))
    if outcome != "no_approval":
        world.data["approvals"]["prior_approval"] = dict(lead_id=BUYER, quote_id=qid)
        approval = dict(lead_id=BUYER, approval_id="prior_approval", quote_id=qid, message_id="yes")
        if outcome in {"hosted_approval", "unclear_source", "nonadjacent"}:
            approval.pop("message_id")
            approval["source"] = "message" if outcome != "unclear_source" else "dev"
        if outcome == "nonadjacent":
            world.event("lead.updated", BUYER)
        if outcome == "invalid_receipt":
            approval["approval_id"] = "not/an/id"
        world.event("customer.approval_recorded", BUYER, payload=approval)
    if outcome == "changed_mind":
        world.event("message.received", BUYER, channel="email", thread_id="t", message=dict(
            direction="inbound", sender="synthetic_customer_ai", message_id="wait", text="I need more time."))
    if outcome == "wrong_price":
        world.data["messages"]["offer"]["text"] = price.replace("231.20", "111.11")
    if outcome == "wrong_thread":
        world.data["messages"]["offer"]["thread_id"] = "other"
    if outcome == "wrong_sender":
        world.data["messages"]["offer"]["sender"] = "synthetic_customer_ai"
    if outcome == "unknown_direction":
        world.data["messages"]["offer"].pop("direction")
    if outcome == "other_hold":
        world.data["holds"]["second_hold"] = {**hold, "hold_id": "second_hold"}
    if outcome == "revoked":
        world.data["leads"][BUYER]["permissions"]["email"] = False
    if outcome == "written_only":
        world.data["leads"][BUYER]["permissions"]["voice"] = False
    if outcome == "read":
        world.data["messages"]["offer"]["status"] = "read"
    if outcome == "expired_hold":
        hold["expires_at"] = (world.now - timedelta(minutes=1)).isoformat()
    if outcome == "released_hold":
        hold["state"] = "released"
    if outcome == "large_run":
        for i in range(201):
            foreign = dict(lead_id="another_lead")
            world.data["quotes"][f"q{i}"] = {**quote, **foreign, "quote_id": f"q{i}"}
            world.data["holds"][f"h{i}"] = {**hold, **foreign, "hold_id": f"h{i}", "quote_id": f"q{i}", "state": "released"}
            world.data["orders"][f"o{i}"] = {**foreign, "order_id": f"o{i}", "state": "cancelled",
                                             "tier_id": "pass_community", "quantity": 1, "hold_id": f"h{i}"}


@pytest.mark.parametrize("outcome", [*sorted(APPROVED), "no_approval", "changed_mind", "wrong_price",
                                     "wrong_thread", "other_hold", "revoked", "unclear_source", "nonadjacent",
                                     "invalid_receipt", "changed_before_confirm", "student_pending", "expired_hold",
                                     "released_hold", "wrong_sender", "unknown_direction"])
async def test_start_with_existing_hold_in_hidden_run(outcome, monkeypatch):
    async with setup(kind="hidden", expected_kind="hidden") as (world, _):
        if outcome != "late_hold":
            prior_checkout(world, outcome)
        # No local checkpoint or outbox from the agent that created the hold.
        db = Store(":memory:")
        api = Sandbox("mock", db, transport=world.transport, expected_kind="hidden")
        model = Perception(db)
        try:
            worker = Worker(api, model, await bootstrap(api), only_lead=BUYER)
            if outcome == "late_hold":
                prior_checkout(world, outcome)
            if outcome == "changed_before_confirm":
                read = api.read
                async def change_on_confirm(path, **params):
                    if path == "messages/offer" and db.state(api.run, BUYER).get("stage") == "confirm":
                        world.data["messages"]["offer"]["status"] = "failed"
                    return await read(path, **params)
                monkeypatch.setattr(api, "read", change_on_confirm)
            world.calls.clear()
            world.lose_confirm = outcome in APPROVED
            await worker.sweep()
            await worker.sweep()
            writes = [(path, body, key) for method, path, body, key in world.calls if method != "GET"]
            assert not any(path in {"simulations/start", "messages", "quotes", "ticket-holds",
                                    "dev/customer-approval"} or path.startswith("ticket-holds/") for path, _, _ in writes)
            if outcome in APPROVED:
                confirms = [(b, k) for p, b, k in writes if p == "orders/confirm"]
                assert len(confirms) == 2 and confirms[0] == confirms[1]
                assert confirms[0][0] == dict(quote_id="prior_quote", hold_id="prior_hold", approval_id="prior_approval")
                order, = [r for r in world.data["orders"].values() if r["lead_id"] == BUYER]
                assert order["hold_id"] == "prior_hold"
                assert order["amount_usd"] == world.data["quotes"]["prior_quote"]["final_price_usd"]
                assert order["state"] == ("pending_approval" if outcome == "student_approved" else "confirmed_mock")
            else:
                assert not world.data["orders"] and not any(p == "orders/confirm" for p, _, _ in writes)
                assert sum(a["type"] == "follow_up_task" for a in world.data["activities"]) == 1
                assert world.data["holds"]["prior_hold"]["state"] == ("released" if outcome == "released_hold" else "active")
        finally:
            await model.close()
            await api.close()
            db.close()


@pytest.mark.parametrize(("order_state", "label"), [("confirmed_mock", "Mevcut sipariş"),
                                                    ("pending_approval", "Mevcut sipariş onay bekliyor")])
async def test_inherited_receipt_visible_without_new_sale(order_state, label):
    async with setup() as (world, worker):
        world.data["orders"]["existing"] = dict(order_id="existing", lead_id=BUYER, tier_id="pass_founder",
            quantity=1, quote_id="old_quote", hold_id="old_hold", state=order_state,
            amount_usd="231.20", payment_status="not_charged")
        worker = Worker(worker.api, worker.model, await bootstrap(worker.api), only_lead=BUYER)
        world.calls.clear()
        await worker.sweep()
        html = render(worker.api.store.db, worker.api.run)
        assert f'data-status="{label}"' in html and ">existing<" in html
        assert '<b>0</b><span>Doğrulanan satış' in html
        assert not any(method != "GET" for method, *_ in world.calls)


async def test_removed_receipt_reopens_review_without_reselling():
    async with setup() as (world, worker):
        lid = "lead_010"
        receipt = dict(order_id="old", lead_id=lid, tier_id="pass_founder", quantity=1,
                       state="confirmed_mock", amount_usd="231.20", payment_status="not_charged")
        world.data["orders"]["old"] = receipt
        world.event("order.confirmed_mock", lid, order_id="old")
        api = worker.api
        worker = Worker(api, worker.model, await bootstrap(api), only_lead=lid)
        assert 'data-status="Mevcut sipariş"' in render(api.store.db, api.run)
        receipt["state"] = "cancelled"
        worker = Worker(api, worker.model, await bootstrap(api), only_lead=lid)
        world.calls.clear()
        await worker.sweep()
        card = render(api.store.db, api.run).split(f'id="kayit-{lid}"', 1)[1].split("</details>", 1)[0]
        assert 'data-status="Sipariş kaydı doğrulanmalı"' in card and ">old<" not in card
        assert api.store.booking_observed(api.run, lid)
        assert not any(method != "GET" for method, *_ in world.calls)


async def test_two_preexisting_receipts_display_both_for_review():
    async with setup() as (world, worker):
        for oid in ("old_a", "old_b"):
            world.data["orders"][oid] = dict(order_id=oid, lead_id=BUYER, tier_id="pass_founder", quantity=1,
                state="confirmed_mock", amount_usd="231.20", payment_status="not_charged")
        api = worker.api
        worker = Worker(api, worker.model, await bootstrap(api), only_lead=BUYER)
        world.calls.clear()
        await worker.sweep()
        card = render(api.store.db, api.run).split(f'id="kayit-{BUYER}"', 1)[1].split("</details>", 1)[0]
        assert 'data-status="Sipariş kaydı doğrulanmalı"' in card and ">old_a, old_b<" in card
        assert not any(method != "GET" for method, *_ in world.calls)
