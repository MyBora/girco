import pytest

from agent.core.compliance import Blocked
from agent.runtime.actor import bootstrap
from agent.runtime.booking_review import review
from agent.runtime.crm_view import render
from test_m2 import setup


def scenario(world, monkeypatch, *, visible=True):
    get = world.get
    row = {"id": "sc_07", "lead_id": "lead_010", "visibility": "open" if visible else "hidden"}
    monkeypatch.setattr(world, "get", lambda p, params: [row] if p == "scenarios" else get(p, params))


async def test_unverified_booking_is_reconciled_once_without_asking_for_checkout(monkeypatch):
    async with setup() as (world, worker):
        scenario(world, monkeypatch)
        world.wa_reply = "Evet, onay mailimi aldım."
        before = render(worker.api.store.db, worker.api.run)
        assert "Sipariş kaydı doğrulanmalı" in before
        first = await review(worker.api, "lead_010", "sc_07", wait_seconds=0)
        assert first["reply"] == world.wa_reply and first["orders"] == 0
        assert await review(worker.api, "lead_010", "sc_07", wait_seconds=0) == first
        assert len(world.data["messages"]) == len(world.data["activities"]) == 1
        assert not any(p in {"quotes", "ticket-holds", "orders/confirm", "dev/customer-approval"} for _,p,_,_ in world.calls)
        world.data["orders"]["found"] = dict(lead_id="lead_010", order_id="found", state="confirmed_mock",
                                             quantity=1, tier_id="pass_founder")
        result = await review(worker.api, "lead_010", "sc_07", wait_seconds=0)
        assert result["orders"] == 1 and "message_id" not in result
        await bootstrap(worker.api)
        assert not worker.api.store.db.execute("SELECT 1 FROM booking_discrepancies WHERE lead='lead_010'").fetchone()


@pytest.mark.parametrize("change", ["hidden", "optout", "voice_optout", "prior_message", "hold"])
async def test_booking_review_preserves_existing_contact_and_orders(monkeypatch, change):
    async with setup() as (world, worker):
        scenario(world, monkeypatch, visible=change != "hidden")
        if change == "hold":
            world.data["holds"]["active"] = dict(lead_id="lead_010", hold_id="active", tier_id="pass_founder",
                                                 quantity=1, state="active", expires_at="2028-01-01T00:00:00+00:00")
            assert "message_id" not in await review(worker.api, "lead_010", "sc_07", wait_seconds=0)
        else:
            if change == "optout":
                world.data["leads"]["lead_010"]["permissions"]["opted_out_all"] = True
            if change == "voice_optout":
                worker.api.store.suppress(worker.api.run, "lead_010", "voice")
            if change == "prior_message":
                world.event("message.queued", "lead_010", channel="whatsapp", message_id="prior")
            with pytest.raises(Blocked):
                await review(worker.api, "lead_010", "sc_07", wait_seconds=0)
        assert not world.data["messages"] and not world.data["activities"] and not world.data["audit"]


async def test_booking_email_is_information_only_even_after_customer_says_yes(monkeypatch):
    async with setup() as (world, worker):
        scenario(world, monkeypatch)
        world.wa_reply = "Tabii, bunu e-posta ile ayrıntılı şekilde gönderebilir misiniz?"
        world.email_reply = "Evet, siparişi onaylıyorum."
        result = await review(worker.api, "lead_010", "sc_07", wait_seconds=0)
        assert result["email_reply"] == world.email_reply
        assert await review(worker.api, "lead_010", "sc_07", wait_seconds=0) == result
        assert [m["channel"] for m in world.data["messages"].values()] == ["whatsapp", "email"]
        assert not world.data["holds"] and not world.data["orders"] and not world.data["quotes"]
