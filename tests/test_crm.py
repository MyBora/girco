from datetime import timedelta

import pytest

from agent.core.compliance import Blocked, authorize
from agent.runtime.actor import pages
from test_m2 import elif_actor, only_elif, setup


async def test_direct_email_request_without_whatsapp_permission(monkeypatch):
    async with setup() as (world, worker):
        only_elif(worker)
        lead = world.data["leads"]["lead_014"]
        lead["permissions"]["whatsapp"] = False
        post = world.post
        def direct(path, body, headers, method):
            status, result = post(path, body, headers, method)
            if path.endswith("/turns"):
                result["next"]["text"] = "Founder Pass teklifini istiyorum, e-posta ile gönderin."
            return status, result
        monkeypatch.setattr(world, "post", direct)
        result = await worker.sweep()
        assert result["stages"] == {"done": 1}
        assert [m["channel"] for m in world.data["messages"].values()] == ["email"]
        assert len(world.data["orders"]) == 1 and not world.data["audit"]
        assert world.data["activities"][0]["type"] == "call_summary"


async def test_queued_email_does_not_advance_stage_until_delivery(monkeypatch):
    async with setup() as (world, worker):
        lead = world.data["leads"]["lead_014"]
        lead["deal_stage"] = "qualified"
        world.email_reply = ""
        event = world.event
        def delay(kind, lid, **values):
            if kind == "message.delivered" and values["channel"] == "email":
                return
            return event(kind, lid, **values)
        monkeypatch.setattr(world, "event", delay)
        assert (await elif_actor(worker).run())["stage"] == "accept"
        assert lead["deal_stage"] == "qualified" and not world.data["orders"]
        email = next(m for m in world.data["messages"].values() if m["channel"] == "email")
        event("message.delivered", lead["id"], channel="email", thread_id=email["thread_id"],
              message_id=email["message_id"])
        await elif_actor(worker).run()
        assert lead["deal_stage"] == "proposal_sent" and not world.data["orders"]
        assert sum("E-posta ile teklif iletildi" in a["summary"] for a in world.data["activities"]) == 1


@pytest.mark.parametrize("channel", ["voice", "whatsapp", "email"])
async def test_explicit_handoff_is_one_dated_task_and_stops_contact(channel, monkeypatch):
    async with setup() as (world, worker):
        text = "Bir insanla konuşmak istiyorum."
        if channel == "voice":
            post = world.post
            def human(route, body, headers, method):
                status, result = post(route, body, headers, method)
                if route == "simulations/start":
                    result["next"]["text"] = text
                return status, result
            monkeypatch.setattr(world, "post", human)
        elif channel == "whatsapp":
            world.wa_reply = text
        else:
            world.email_reply = text
        actor = elif_actor(worker)
        state = await actor.run()
        assert state["stage"] == "stopped" and state["handoff"]
        await elif_actor(worker).run()
        task, = (a for a in world.data["activities"] if a["type"] == "follow_up_task")
        assert task["due_at"] == (world.now + timedelta(days=1)).isoformat() and text in task["summary"]
        assert world.data["leads"]["lead_014"]["next_action"].startswith("Human handoff")
        assert len(world.data["messages"]) == ["voice", "whatsapp", "email"].index(channel)
        assert not world.data["holds"] and not world.data["orders"]


async def test_stale_card_remerges_human_notes_and_preserves_concurrent_task(monkeypatch):
    async with setup() as (world, worker):
        world.wa_reply = ""
        lead = world.data["leads"]["lead_014"]
        lead["notes"] = "İlk ekip notu."
        post = world.post
        keys = []
        def edit(path, body, headers, method):
            if method == "PATCH":
                keys.append(headers["Idempotency-Key"])
                if len(keys) == 1:
                    lead.update(version=lead["version"] + 1, notes="İlk ekip notu. İkinci ekip notu.",
                                next_action="Ekip üyesi üstlendi")
            return post(path, body, headers, method)
        monkeypatch.setattr(world, "post", edit)
        await elif_actor(worker).run()
        assert len(set(keys)) == 2
        assert lead["notes"].startswith("İlk ekip notu. İkinci ekip notu.") and lead["notes"].count("Son müşteri sözü") == 1
        assert lead["next_action"] == "Ekip üyesi üstlendi"
        assert len(world.data["activities"]) == 1


async def test_crash_during_crm_publication_resumes_without_recontact(tmp_path, monkeypatch):
    path = tmp_path / "recover.db"
    async with setup(path) as (world, worker):
        only_elif(worker)
        finish = worker.api.store.finish
        def crash(key, result):
            if "activity_id" in result and world.data["orders"]:
                raise RuntimeError("lost CRM receipt")
            finish(key, result)
        monkeypatch.setattr(worker.api.store, "finish", crash)
        with pytest.raises(RuntimeError, match="lost CRM receipt"):
            await worker.sweep()
        assert worker.api.store.state(worker.api.run, "lead_014")["stage"] == "done"
    async with setup(path) as (world, worker):
        only_elif(worker)
        await worker.sweep()
        assert not worker.api.store.pending_crm(worker.api.run, "lead_014")
        assert all(p in {"activities", "leads/lead_014"} for m, p, _, _ in world.calls if m != "GET")
        assert len(world.data["orders"]) == 1 and len(world.data["activities"]) == 4


async def test_write_boundary_rejects_bad_activities_and_protected_stages():
    async with setup() as (_, worker):
        ctx = elif_actor(worker).ctx
        for action, body in [
            ("activity", {"lead_id": ctx.lead.id, "summary": "test", "type": "other"}),
            ("activity", {"lead_id": ctx.lead.id, "summary": "test", "type": "follow_up_task", "due_at": "yesterday"}),
            ("patch", {"deal_stage": "booked"}), ("patch", {"deal_stage": "new"}),
        ]:
            with pytest.raises(Blocked):
                authorize(action, body, ctx)


async def test_manual_handoff_between_intake_and_first_dispatch_stops_sales():
    async with setup() as (world, worker):
        world.data["leads"]["lead_014"]["next_action"] = "Human handoff: ekip üyesi devraldı"
        result = await elif_actor(worker).run()
        assert result["stage"] == "stopped" and result["handoff"]
        assert not [c for c in world.calls if c[0] != "GET"]


async def test_scoped_channel_change_and_unified_timeline():
    async with setup() as (world, worker):
        world.wa_reply = "WhatsApp istemiyorum, e-posta ile gönderin."
        state = await elif_actor(worker).run()
        assert state["stage"] == "done" and state["dnc"] == ["whatsapp"]
        assert len(world.data["messages"]) == 2 and not world.data["audit"]
        rows = await pages(worker.api, "leads/lead_014/timeline", limit=2)
        assert {r["kind"] for r in rows} == {"activity", "quote", "hold", "order", "message", "call"}
        assert len({row["id"] for row in rows}) == len(rows)
        assert rows[-1]["kind"] == "activity" and state["order_id"] in rows[-1]["data"]["summary"]
        assert await pages(worker.api, "leads/lead_009/timeline") == []
