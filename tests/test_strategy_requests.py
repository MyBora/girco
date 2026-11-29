import json

import pytest

from agent.core.acceptance import asks_for_time, explicit_yes, only_wants_information, opt_out, program_request
from agent.core.offers import stated_budget
from agent.core.privacy import redact
from test_m2 import elif_actor, setup
from test_track_b_checkout import email_offer, inbound


async def test_program_redirect_remembers_language_and_waits_for_delivery(monkeypatch):
    async with setup() as (world, worker):
        actor = elif_actor(worker)
        post, send_event = world.post, world.event
        world.email_reply = world.wa_reply = ""

        def request_program(path, body, headers, method):
            code, row = post(path, body, headers, method)
            if path.endswith("/turns") and "Uçak ve otel" in row["next"]["text"]:
                row["next"]["text"] = "WhatsApp’tan yazmayın, programı İngilizce e-postayla gönderin."
            return code, row

        def delay_delivery(kind, lead, **fields):
            if kind != "message.delivered":
                return send_event(kind, lead, **fields)

        monkeypatch.setattr(world, "post", request_program)
        monkeypatch.setattr(world, "event", delay_delivery)
        state = await actor.run()
        assert state["stage"] == "program_delivery" and "whatsapp" in state["dnc"]
        assert state["language"] == "tr" and state["program_language"] == "en"
        message, = world.data["messages"].values()
        assert message["channel"] == "email" and "published schedule" in message["text"]
        assert not world.data["quotes"] and not world.data["orders"]
        await actor.run()
        for _ in range(2):
            send_event("message.delivered", actor.lead_id, channel="email", thread_id=message["thread_id"],
                       message_id=message["message_id"])
        await actor.run()
        await actor.run()
        assert len(world.data["messages"]) == 1
        assert sum("programı teslim edildi" in a["summary"] for a in world.data["activities"]) == 1
        assert world.data["leads"][actor.lead_id]["preferred_language"] == worker.leads[actor.lead_id].preferred_language


async def test_budget_from_whatsapp_is_scoped_to_customer_and_not_replaced_by_late_event(monkeypatch):
    async with setup() as (world, worker):
        lead, _, _ = await email_offer(world, worker, monkeypatch)
        latest = inbound(world, lead, "whatsapp", "wa_budget", "cap", "İki bilet için toplam sınırım 250 USD.")
        actor = elif_actor(worker)
        await actor.run()
        state = await actor.run()
        assert state.get("terminal") == "over budget" and not world.data["holds"] and not world.data["orders"]
        assert world.data["leads"][lead]["budget_usd"] == 250 and state["budget_evidence"]["source"] == "cap"
        old = inbound(world, lead, "email", "old_thread", "old_cap", "My total budget is $900.")
        old["sequence"] = latest["sequence"] - 1
        await actor.refresh()
        assert actor.s["budget_evidence"]["amount"] == "250"
        assert len(world.data["messages"]) == 1


async def test_affordable_alternative_requires_new_preference_and_never_books():
    async with setup() as (world, worker):
        actor = elif_actor(worker)
        lead = world.data["leads"][actor.lead_id]
        lead["budget_usd"] = 220
        world.wa_reply = world.email_reply = ""
        await actor.run()
        state = await actor.run()
        msg, = world.data["messages"].values()
        assert state["stage"] == "budget_choice" and "Community Pass" in msg["text"]
        inbound(world, actor.lead_id, msg["channel"], msg["thread_id"], "explore", "Evet", reply_to=msg["message_id"])
        await actor.run()
        task, = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
        assert "Community Pass" in task["summary"] and not world.data["holds"] and not world.data["orders"]


async def test_declared_iso_currency_budget_prevents_over_budget_checkout(monkeypatch):
    async with setup() as (world, worker):
        post = world.post

        def declare_budget(path, body, headers, method):
            status, result = post(path, body, headers, method)
            if path == "simulations/start":
                result["next"]["text"] = "My total budget is USD 150."
            return status, result

        monkeypatch.setattr(world, "post", declare_budget)
        actor = elif_actor(worker)
        await actor.run()
        assert not world.data["orders"] and not world.data["holds"]
        assert world.data["leads"][actor.lead_id]["budget_usd"] == 150
        assert actor.s["budget_evidence"]["channel"] == "voice"


async def test_same_ok_can_request_email_but_cannot_confirm_an_order():
    async with setup() as (world, worker):
        world.wa_reply = world.email_reply = "OK"
        state = await elif_actor(worker).run()
        assert state["stage"] == "stopped" and not world.data["orders"] and not world.data["holds"]
        mail = [m for m in world.data["messages"].values() if m["channel"] == "email"]
        assert len(mail) == 2 and all(state["asked_quote"] in m["text"] for m in mail)


async def test_contextual_price_question_uses_current_list_price(monkeypatch):
    async with setup() as (world, worker):
        original = world.post
        def objections(path, body, headers, method):
            code, result = original(path, body, headers, method)
            if path == "simulations/start":
                result["next"]["text"] = "Pahalı."
            elif path.endswith("/turns") and "toplam masraf" in body["text"]:
                result["next"]["text"] = "Bilet fiyatı."
            return code, result
        monkeypatch.setattr(world, "post", objections)
        await elif_actor(worker).run()
        turns = [b["text"] for _, path, b, _ in world.calls if path.endswith("/turns")]
        assert "toplam masraf" in turns[0] and "289 USD" in turns[1]


async def test_payment_details_do_not_enter_agent_storage_or_crm():
    async with setup() as (world, worker):
        sample = "4242 4242 4242 4242"
        account = "TR00 0000 0000 0000 0000 0000 00"
        world.email_reply = f"Nasıl ödeyebilirim? Kartım {sample}, IBAN {account}."
        state = await elif_actor(worker).run()
        assert state["handoff"] and not world.data["orders"]
        task, = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
        assert "Ödeme" in task["summary"]
        db = worker.api.store.db
        persisted = [json.dumps(world.data["activities"]), json.dumps(state)]
        for table in ("events", "crm_records", "leads_local", "outbox", "decisions", "travel_trials", "mock_world"):
            persisted.extend(str(row) for row in db.execute("SELECT * FROM " + table))
        assert all(sample not in row and account not in row for row in persisted)


def test_source_facts_do_not_confuse_payment_numbers_prices_or_ambiguous_caps():
    assert redact("2 bilet, 231.20 USD. Teklif quote_014.") == "2 bilet, 231.20 USD. Teklif quote_014."
    assert stated_budget("İki kişi için toplam sınırım 250 USD.") == 250
    assert stated_budget("Our total budget is $250.50.") == 250.5
    assert stated_budget("Bütçem USD 150,50.") == 150.5
    for text in ("Bütçem kişi başı 250 USD", "My budget is $250 or $280", "My budget is $1,000",
                 "250 EUR", "Is the total $250?", "My budget is $250 per ticket",
                 "My budget is USD 1,000", "My budget is USD 1 500", "My budget is USD 150-200",
                 "My budget is USD 150 or 200", "My budget is USD 150 or $200", "My budget is USD 150 per ticket"):
        assert stated_budget(text) is None
    assert opt_out("Bu kadar yeter.", "email") == "all"
    assert asks_for_time("Şimdilik değil.") and not opt_out("Şimdilik değil.", "whatsapp")
    assert opt_out("WhatsApp’tan değil e-postadan yazın.", "whatsapp") == "whatsapp"
    assert explicit_yes("Tamam alalım.") and not explicit_yes("OK")


def test_deferred_decision_preserves_requested_content_and_latest_contact_scope():
    assert asks_for_time("Takvime bakıp ben size dönerim.")
    assert not asks_for_time("Ben size dönerim. Programı şimdi e-postayla gönderin.")
    assert program_request("Programı şimdi e-postayla gönderin. Teklif istemiyorum.") == "email"
    assert program_request("Programı göndermeyin, fiyatı soruyorum.") is None
    assert opt_out("E-postaları artık bana göndermeyin.", "voice") == "email"
    assert opt_out("E-postaları göndermeye devam edin.", "email") is None
    assert only_wants_information("I just need to know whether the hotel is covered.")
    assert not only_wants_information("Otel masrafı dahil mi? Sonra teklifi konuşalım.")
