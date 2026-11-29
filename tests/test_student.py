import pytest

from agent.core.compliance import Blocked, authorize
from agent.runtime.actor import Journey
from agent.runtime.crm_view import status
from test_m2 import setup


LEAD = "lead_005"
TIER = "pass_student"


async def request_review(world, worker, lead=LEAD, tier=TIER):
    worker.only_lead = lead
    await worker.sweep()
    requests = [body for method, path, body, _ in world.calls
                if method == "POST" and path == "eligibility-requests"]
    assert [(r["lead_id"], r["tier_id"]) for r in requests] == [(lead, tier)]
    record, = world.data["eligibility-requests"].values()
    assert record["state"] == "requested"
    assert record["request_id"] in world.data["leads"][lead]["notes"]
    assert "bekleniyor" in world.data["leads"][lead]["next_action"]
    assert not world.data["quotes"] and not world.data["holds"] and not world.data["orders"]
    return record


@pytest.mark.parametrize("decision", ["approved", "rejected"])
async def test_investor_uses_profile_review_and_separate_order_approval(decision):
    async with setup() as (world, worker):
        lead, tier = "lead_002", "pass_investor"
        request = await request_review(world, worker, lead, tier)
        notice, = world.data["messages"].values()
        assert "Investor Pass" in notice["text"] and ".edu" not in notice["text"]
        world.email_reply = ""
        world.decide_eligibility(request["request_id"], decision)
        await worker.sweep()
        assert not world.data["orders"] and not world.data["holds"]
        if decision == "rejected":
            assert not world.data["quotes"] and "reddedildi" in world.data["leads"][lead]["notes"]
            return
        quote, = world.data["quotes"].values()
        assert (quote["tier_id"], quote["final_price_usd"], quote["campaign_code"]) == (tier, 549, None)
        email, = [m for m in world.data["messages"].values() if m["channel"] == "email"]
        assert "Investor Pass" in email["text"] and quote["quote_id"] in email["text"]
        world.event("message.received", lead, channel="email", thread_id=email["thread_id"],
                    message=dict(message_id="buy", text="I confirm this order", direction="inbound", in_reply_to=email["message_id"],
                                 sender="synthetic_customer_ai"))
        world.lose_confirm = True
        await worker.sweep()
        await worker.sweep()
        order, = world.data["orders"].values()
        assert (order["lead_id"], order["tier_id"], order["quantity"], order["amount_usd"],
                order["state"], order["payment_status"]) == (lead, tier, 1, 549, "pending_approval", "not_charged")
        assert worker.api.store.state(worker.api.run, lead)["order_id"] == order["order_id"]
        assert len(world.data["eligibility-requests"]) == len(world.data["holds"]) == 1


async def test_missing_document_and_pending_review_survive_restart(tmp_path):
    path = tmp_path / "student.db"
    async with setup(path) as (world, worker):
        world.data["leads"][LEAD]["student_verified"] = False
        record = await request_review(world, worker)
        notice, = world.data["messages"].values()
        assert ".edu" in notice["text"] and "belge" in notice["text"]
    async with setup(path) as (world, worker):
        worker.only_lead = LEAD
        await worker.sweep()
        assert list(world.data["eligibility-requests"]) == [record["request_id"]]
        assert not [p for method, p, _, _ in world.calls if method != "GET"]


async def test_foreign_decision_cannot_approve_pending_student():
    async with setup() as (world, worker):
        request = await request_review(world, worker)
        for field, value in (("lead_id", "someone_else"), ("tier_id", "pass_investor"), ("request_id", "other")):
            wrong = {**request, "state": "approved", field: value}
            world.data["eligibility-requests"]["foreign"] = wrong
            world.event("eligibility.approved", LEAD, payload=wrong)
            await worker.sweep()
            assert not world.data["quotes"] and not world.data["holds"] and not world.data["orders"]


async def test_rejected_student_stops_and_records_decision():
    async with setup() as (world, worker):
        request = await request_review(world, worker)
        world.decide_eligibility(request["request_id"], "rejected")
        await worker.sweep()
        await worker.sweep()
        assert "reddedildi" in world.data["leads"][LEAD]["notes"]
        assert any("reddedildi" in m["text"] for m in world.data["messages"].values())
        assert not world.data["quotes"] and not world.data["holds"] and not world.data["orders"]


async def test_rejection_is_recorded_when_notice_channel_is_withdrawn():
    async with setup() as (world, worker):
        request = await request_review(world, worker)
        world.data["leads"][LEAD]["permissions"]["whatsapp"] = False
        world.decide_eligibility(request["request_id"], "rejected")
        await worker.sweep()
        assert "reddedildi" in world.data["leads"][LEAD]["notes"]
        assert len(world.data["messages"]) == 1 and not world.data["audit"]


async def test_immediate_rejection_before_first_status_message(monkeypatch):
    async with setup() as (world, worker):
        worker.only_lead = LEAD
        post = world.post

        def decide_after_submission(path, body, headers, method):
            status_code, row = post(path, body, headers, method)
            if path == "eligibility-requests":
                receipt = dict(row)
                world.decide_eligibility(row["request_id"], "rejected")
                return status_code, receipt
            return status_code, row

        monkeypatch.setattr(world, "post", decide_after_submission)
        await worker.sweep()
        await worker.sweep()
        assert "reddedildi" in world.data["leads"][LEAD]["notes"]
        assert len(world.data["messages"]) == 1 and not world.data["quotes"]


@pytest.mark.parametrize("change", [
    {"interest": False}, {"open_issue": True}, {"dnc": ["whatsapp"]}, {"terminal": "declined"}
])
async def test_student_application_cannot_bypass_offer_gate(change):
    async with setup() as (_, worker):
        j = Journey(worker.api, worker.model, worker.run, worker.leads[LEAD], worker.tickets, worker.campaigns)
        j.s.update(interest=True, offer_channel="whatsapp")
        j.s.update(change)
        with pytest.raises(Blocked):
            authorize("eligibility", {"lead_id": LEAD, "tier_id": TIER}, j.ctx)


async def test_eligibility_customer_answer_and_order_receipt_are_separate():
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        request = await request_review(world, worker)
        world.email_reply = ""
        world.decide_eligibility(request["request_id"], "approved")
        await worker.sweep()
        quote, = world.data["quotes"].values()
        assert (quote["lead_id"], quote["tier_id"], quote["quantity"]) == (LEAD, TIER, 1)
        email, = [m for m in world.data["messages"].values() if m["channel"] == "email"]
        assert "Student Pass" in email["text"] and quote["quote_id"] in email["text"]
        assert not world.data["holds"] and not world.data["orders"]
        world.event("message.received", LEAD, channel="email", thread_id=email["thread_id"],
                    message=dict(message_id="customer_yes", text="Evet, siparişi onaylıyorum.", direction="inbound",
                                 in_reply_to=email["message_id"], sender="synthetic_customer_ai"))
        world.event("eligibility.approved", LEAD, quote_id=quote["quote_id"], approval_id="eligibility_only")
        await worker.sweep()
        assert not world.data["holds"] and not world.data["orders"]
        world.data["approvals"]["purchase"] = {"quote_id": quote["quote_id"], "lead_id": LEAD}
        world.event("customer.approval_recorded", LEAD, quote_id=quote["quote_id"], approval_id="purchase")
        world.event("lead.updated", LEAD)
        world.lose_confirm = True
        await worker.sweep()
        world.decide_eligibility(request["request_id"], "approved")
        await worker.sweep()
        order, = world.data["orders"].values()
        assert (order["lead_id"], order["tier_id"], order["quantity"], order["amount_usd"],
                order["state"], order["payment_status"]) == (LEAD, TIER, 1, quote["final_price_usd"],
                                                               "pending_approval", "not_charged")
        state = worker.api.store.state(worker.api.run, LEAD)
        assert state["order_id"] == order["order_id"]
        assert "bekliyor" in status(world.data["leads"][LEAD], state, set(), "interested")
        assert len(world.data["holds"]) == len(world.data["eligibility-requests"]) == 1
        assert not world.data["audit"]


@pytest.mark.parametrize("change", ["price", "newer_condition", "newer_decline"])
async def test_student_purchase_approval_cannot_outlive_quote_or_customer_answer(change):
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        request = await request_review(world, worker)
        world.decide_eligibility(request["request_id"], "approved")
        await worker.sweep()
        old = worker.api.store.state(worker.api.run, LEAD)
        assert old["stage"] == "approval" and old["evidence"]
        qid = old["asked_quote"]
        world.data["approvals"]["purchase"] = {"quote_id": qid, "lead_id": LEAD}
        world.event("customer.approval_recorded", LEAD, quote_id=qid, approval_id="purchase")
        if change == "price":
            world.data["version"] += 1
            next(t for t in world.seed["tiers"] if t["id"] == TIER)["price_usd"] = 82
            world.email_reply = ""
            world.event("lead.updated", LEAD)
        else:
            text = "Wait, I need to check my budget." if change == "newer_condition" else "İlgilenmiyorum."
            world.event("message.received", LEAD, channel="whatsapp", thread_id="other_thread",
                        message={"message_id": "latest", "text": text, "sender": "synthetic_customer_ai"})
        await worker.sweep()
        assert not world.data["holds"] and not world.data["orders"]
        assert len(world.data["eligibility-requests"]) == 1
        if change == "price":
            current = worker.api.store.state(worker.api.run, LEAD)
            assert current["asked_quote"] != qid and not current["evidence"]
            assert "82.00 USD" in world.data["messages"][current["email"]["message_id"]]["text"]


@pytest.mark.parametrize(("field", "value"), [("state", "confirmed_mock"), ("amount_usd", 1),
                                             ("lead_id", "other"), ("tier_id", "pass_founder"),
                                             ("quantity", 2), ("payment_status", "charged")])
async def test_invalid_student_receipt_is_sent_to_review(monkeypatch, field, value):
    async with setup() as (world, worker):
        request = await request_review(world, worker)
        world.decide_eligibility(request["request_id"], "approved")
        post = world.post

        def alter_receipt(path, body, headers, method):
            code, row = post(path, body, headers, method)
            return code, {**row, field: value} if path == "orders/confirm" else row

        monkeypatch.setattr(world, "post", alter_receipt)
        await worker.sweep()
        await worker.sweep()
        state = worker.api.store.state(worker.api.run, LEAD)
        assert state.get("handoff") and not state.get("order_id")
        assert len(world.data["orders"]) == 1
        assert sum(path == "orders/confirm" for _, path, _, _ in world.calls) == 1
