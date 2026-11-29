"""Frozen local outcomes for the booking recovery experiment. No external services."""
import asyncio
from datetime import timedelta

import pytest

from agent.runtime.actor import Journey
from agent.adapters.mock_sandbox import Fault
from test_m2 import setup


@pytest.mark.parametrize("visible_on", [2, None], ids=["late_receipt", "unresolved_receipt"])
async def test_reconcile_after_consent_is_withdrawn(visible_on, monkeypatch):
    async with setup() as (world, worker):
        lead = worker.only_lead = "lead_005"
        await worker.sweep()
        request, = world.data["eligibility-requests"].values()
        world.decide_eligibility(request["request_id"], "approved")
        world.lose_confirm = True
        original_get = world.get
        reads = []

        def delayed_list(path, params):
            if path == "orders" and params.get("lead_id") == lead and world.data["orders"]:
                reads.append(path)
                if visible_on is None or len(reads) < visible_on:
                    return world.page([], params)
            return original_get(path, params)

        async def withdraw(_):
            world.event("message.received", lead, channel="email",
                        message={"message_id": "stop_after_commit", "text": "Do not contact me."})

        monkeypatch.setattr(world, "get", delayed_list)
        monkeypatch.setattr(worker.api, "sleep", withdraw)
        await worker.sweep()
        db = worker.api.store
        state = db.state(worker.api.run, lead)
        assert state["stage"] == "reconcile_order"
        assert "araştırılıyor" in world.data["leads"][lead]["next_action"]
        for _ in range(5):
            world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
            await worker.sweep()
        state = db.state(worker.api.run, lead)
        order, = world.data["orders"].values()
        assert len(world.data["holds"]) == 1
        writes = [p for m, p, _, _ in world.calls if m in {"POST", "DELETE"}]
        assert writes.count("orders/confirm") == 1
        assert all(p == "activities" for p in writes[writes.index("orders/confirm") + 1:])
        if visible_on:
            assert len(reads) == visible_on
            assert state["order_id"] == order["order_id"] and state["order_state"] == "pending_approval"
        else:
            assert len(reads) == 3 and state["stage"] == "stopped" and not state.get("order_id")
            tasks = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
            assert len(tasks) == 1 and "makbuz" in tasks[0]["summary"].lower()


async def test_two_approved_buyers_compete_for_one_remaining_seat():
    async with setup() as (world, worker):
        world.email_reply = ""
        leads = [v for v in worker.leads.values() if v.segment == worker.leads["lead_014"].segment
                 and v.interested_tier == "pass_founder" and worker.priority(v, {}, False) is not None
                 and v.permissions.email and v.permissions.whatsapp and v.budget_usd >= 289][:2]
        assert len(leads) == 2
        actors = [Journey(worker.api, worker.model, worker.run, v, worker.tickets, worker.campaigns,
                          helper=True, wait_seconds=0) for v in leads]
        for actor in actors:
            state = await actor.run()
            prompt = state["email"]
            world.event("message.received", actor.lead_id, channel="email", thread_id=prompt["thread_id"],
                        message={"message_id": "yes_" + actor.lead_id, "in_reply_to": prompt["message_id"], "text": "Yes",
                                 "direction": "inbound", "sender": "synthetic_customer_ai"})
        tier = next(t for t in world.seed["tiers"] if t["id"] == "pass_founder")
        tier["capacity"] = tier["confirmed"] + tier["held"] + 1
        states = await asyncio.gather(*(actor.run() for actor in actors))
        order, = world.data["orders"].values()
        assert order["quantity"] == 1 and world.inventory(tier)["available"] == 0
        assert len(world.data["holds"]) == 1
        assert sum(s.get("terminal") == "sold out" for s in states) == 1
        loser = next(s for s in leads if s.id != order["lead_id"])
        assert "tükendi" in world.data["leads"][loser.id]["notes"]


async def test_two_expirations_close_with_one_crm_result(monkeypatch):
    async with setup() as (world, worker):
        worker.only_lead = "lead_014"
        post = world.post
        def expire(path, body, headers, method):
            if path == "orders/confirm":
                world.data["holds"][body["hold_id"]]["state"] = "expired"
                raise Fault(409, "HOLD_EXPIRED")
            return post(path, body, headers, method)
        monkeypatch.setattr(world, "post", expire)
        await worker.sweep()
        await worker.sweep()
        state = worker.api.store.state(worker.api.run, worker.only_lead)
        assert state["terminal"] == "hold expired twice"
        assert len(world.data["holds"]) == 2 and not world.data["orders"]
        tier = next(t for t in world.seed["tiers"] if t["id"] == "pass_founder")
        assert world.inventory(tier)["held"] == tier["held"]
        assert sum("İki rezervasyonun süresi doldu" in a["summary"] for a in world.data["activities"]) == 1


async def test_hidden_purchase_receipt_must_match_customer_message_and_quote(monkeypatch):
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        worker.only_lead = lead = "lead_014"
        await worker.sweep()
        state = worker.api.store.state(worker.api.run, lead)
        assert state["stage"] == "approval"
        original = world.get
        evidence = {"quote_id": "other", "approval_id": "receipt", "lead_id": lead}
        def timeline(path, params):
            page = original(path, params)
            if path == f"leads/{lead}/timeline":
                for row in page["data"]:
                    if row["id"] == state["evidence"]:
                        row["data"] = {**row["data"], "approval": evidence}
            return page
        monkeypatch.setattr(world, "get", timeline)
        world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
        await worker.sweep()
        assert not world.data["orders"] and not world.data["holds"]
        evidence["quote_id"] = state["asked_quote"]
        world.data["approvals"]["receipt"] = {"lead_id": lead, "quote_id": state["asked_quote"]}
        world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
        await worker.sweep()
        assert len(world.data["orders"]) == 1
        assert not any(path.startswith("dev/") for _, path, _, _ in world.calls)


@pytest.mark.parametrize("reuse_id", [False, True])
async def test_hidden_reconfirmation_waits_for_fresh_server_receipt(reuse_id):
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        worker.only_lead = lead = "lead_014"
        assert (await worker.sweep())["stages"] == {"approval": 1}
        store, run = worker.api.store, worker.api.run
        first = store.state(run, lead)
        quote = first["asked_quote"]
        # The event exists, but confirm returns GUEST_CONFIRMATION_MISSING for this receipt.
        world.event("customer.approval_recorded", lead, quote_id=quote, approval_id="obsolete")
        world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
        await worker.sweep()
        state = store.state(run, lead)
        assert [body["approval_id"] for _, path, body, _ in world.calls if path == "orders/confirm"] == ["obsolete"]
        assert state["stage"] == "approval" and state["evidence"] != first["evidence"]
        assert len(world.data["holds"]) == 1 and not world.data["orders"]
        assert next(iter(world.data["holds"].values()))["state"] == "released"

        fresh = "obsolete" if reuse_id else "fresh"
        world.data["approvals"][fresh] = {"lead_id": lead, "quote_id": quote}
        world.event("customer.approval_recorded", lead, quote_id=quote, approval_id=fresh, message_id=state["evidence"])
        world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
        assert (await worker.sweep())["stages"] == {"done": 1}
        assert len(world.data["orders"]) == 1
        assert [body["approval_id"] for _, path, body, _ in world.calls if path == "orders/confirm"] == ["obsolete", fresh]
