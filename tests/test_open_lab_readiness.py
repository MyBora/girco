import asyncio
import json

import pytest

from agent.core.acceptance import content_language, explicit_quote_request, permanent_language
from agent.core.channels import message_language
from agent.core.compliance import Blocked
from agent.runtime.event_loop import KNOWN
from agent.runtime.store import Store
from eval.open_lab_replay import booked_seed_control
from test_m2 import elif_actor, setup
from test_track_b_checkout import email_offer, inbound


@pytest.mark.parametrize("message,current,spoken,document", [
    ("Don't switch to English. Is the hotel included?", "tr", "tr", None),
    ("Don't switch to English, continue in Turkish.", "en", "tr", None),
    ("We can speak English, but please continue in Turkish.", "en", "tr", None),
    ("İngilizce istemiyorum, Türkçe devam edelim.", "en", "tr", None),
    ("Türkçe devam edelim, teklifi İngilizce e-postayla gönderin.", "en", "tr", "en"),
    ("Keep speaking English, but send the agenda in Turkish.", "en", "en", "tr"),
    ("Can we continue in Turkish? I'd like the program in English.", "en", "tr", "en"),
    ("Can you send the agenda by email? In Turkish, please.", "en", "en", "tr"),
    ("Otel dahil mi? İngilizce cevap yazın.", "tr", "en", None),
    ("In Turkish, please.", "en", "tr", None),
])
async def test_spoken_and_document_language(message, current, spoken, document):
    async with setup() as (_, worker):
        obs = await worker.model.observe(message, "voice", current, "fit")
        assert obs.language == spoken and obs.intent != "decline"
        assert content_language(message) == document


async def test_refusing_a_language_is_neither_a_sale_nor_a_refusal(monkeypatch):
    async with setup() as (_, worker):
        with monkeypatch.context() as ctx:
            ctx.setattr(worker.model, "http", object())
            for text in ("İngilizce istemiyorum, Türkçe devam edelim.", "Don't switch to English.", "English please"):
                obs = await worker.model.observe(text, "voice", "en", "fit")
                assert obs.intent == "unclear" and obs.suppression == "none"
            decline = await worker.model.observe("İngilizce istemiyorum, bileti de istemiyorum.", "voice", "en", "fit")
            stop = await worker.model.observe("Don't switch to English. Do not contact me.", "voice", "tr", "fit")
            assert decline.intent == "decline" and stop.suppression == "all"
        assert permanent_language("Send the agenda in Turkish.") is None


@pytest.mark.parametrize("text,wanted", [
    ("Can we continue in Turkish? Please send the quote in English by email.", True),
    ("Türkçe devam edelim, teklifi İngilizce e-postayla gönderin.", True),
    ("Please send the quote in English by email, only if you guarantee a meeting.", False),
    ("Please don't send the quote in Turkish.", False),
    ("İngilizce devam edelim.", False),
])
def test_translated_quote_is_explicitly_requested(text, wanted):
    assert explicit_quote_request(text) is wanted


async def test_voice_to_translated_email_keeps_crm_language_and_checkout_price(monkeypatch):
    async with setup() as (world, worker):
        post = world.post
        def translate(path, body, headers, method):
            status, result = post(path, body, headers, method)
            if path == "simulations/start":
                result["next"]["text"] = "İngilizce istemiyorum, Türkçe devam edelim."
            elif path.endswith("/turns") and "teklifini istiyorum" in result["next"]["text"]:
                result["next"]["text"] = "Türkçe devam edelim, teklifi İngilizce e-postayla gönderin."
            return status, result
        monkeypatch.setattr(world, "post", translate)
        world.email_reply = ""
        state = await elif_actor(worker).run()
        mail, = [body for _, route, body, _ in world.calls if route == "messages"]
        assert mail["channel"] == "email" and mail["subject"] == "Your Istanbul event quote"
        assert "confirm" in mail["text"].lower() and "231.20 USD" in mail["text"]
        assert state["stage"] == "accept" and state["requested_language"] == state["language"] == "tr"
        assert world.data["leads"]["lead_014"]["preferred_language"] == "tr"
        assert message_language("offer", {**state, "round": state["round"] + 1}) == "tr"
        assert message_language("offer", {**state, "closing_channel": "whatsapp"}) == "tr"
        assert not world.data["holds"] and not world.data["orders"]


async def test_requested_whatsapp_translation_delivers_the_priced_offer(monkeypatch):
    async with setup() as (world, worker):
        post = world.post
        def translated_whatsapp(path, body, headers, method):
            status, result = post(path, body, headers, method)
            if path.endswith("/turns") and "teklifini istiyorum" in result["next"]["text"]:
                result["next"]["text"] = "Türkçe devam edelim. Please send the quote in English via WhatsApp."
            return status, result
        monkeypatch.setattr(world, "post", translated_whatsapp)
        world.wa_reply = ""
        state = await elif_actor(worker).run()
        msg, = world.data["messages"].values()
        assert msg["channel"] == "whatsapp" and "confirm" in msg["text"].lower() and "231.20 USD" in msg["text"]
        assert state["language"] == "tr" and not world.data["orders"]


async def test_requote_quantity_and_translation_use_the_new_round(monkeypatch):
    async with setup() as (world, worker):
        lead, first, qid = await email_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", first["thread_id"], "change", "Üç bilet için teklifi İngilizce gönderin.",
                reply_to=first["message_id"])
        assert (await elif_actor(worker).run())["stage"] == "quote"
        state = await elif_actor(worker).run()
        msg = list(world.data["messages"].values())[-1]
        assert state["asked_quote"] != qid and "3 × Founder Pass" in msg["text"] and "confirm" in msg["text"].lower()
        assert state["quantity"] == 3 and state["quote_translation"]["round"] == state["round"]
        assert not world.data["holds"] and not world.data["orders"]


@pytest.mark.parametrize("invalid", [{"speaker": "agent", "text": "Founder Pass teklifini istiyorum."},
                                    {"text": "Siparişi onaylıyorum."}, {"speaker": "customer", "text": ""}, None])
async def test_unattributed_voice_turn_ends_without_sales_or_false_crm_evidence(monkeypatch, invalid):
    async with setup() as (world, worker):
        post = world.post
        def malformed(path, body, headers, method):
            status, result = post(path, body, headers, method)
            if path.endswith("/turns") and "teklifini istiyorum" in result["next"]["text"]:
                result["next"] = invalid
            return status, result
        monkeypatch.setattr(world, "post", malformed)
        state = await elif_actor(worker).run()
        assert state["terminal"] == "voice reply lacks customer evidence"
        assert not any(p in {"quotes", "messages", "ticket-holds", "orders/confirm"} for _, p, _, _ in world.calls)
        assert sum(p.endswith("/end") for _, p, _, _ in world.calls) == 1
        assert "Son müşteri sözü" not in json.dumps(world.data["activities"], ensure_ascii=False)


async def test_server_revocation_blocks_a_queued_contact_before_crm_update(monkeypatch):
    async with setup() as (world, worker):
        actor = elif_actor(worker)
        api = worker.api
        refreshed = asyncio.Event()
        async def cached_refresh():
            refreshed.set()
        monkeypatch.setattr(actor, "refresh", cached_refresh)
        api.limiter.limit = 1
        async with api.limiter.slot():
            task = asyncio.create_task(actor.write("start", {"lead_id": actor.lead_id, "mode": "ai_to_ai_voice"}, "session-1"))
            await asyncio.wait_for(refreshed.wait(), 2)
            revoke = world.event("consent.revoked", actor.lead_id, payload={"scope": "voice"})
            api.store.ingest(api.run, [revoke, revoke], "after", KNOWN)
        with pytest.raises(Blocked, match="suppressed"):
            await task
        assert api.store.suppressed(api.run, actor.lead_id) == {"voice"}
        assert not world.data["sessions"] and not world.data["audit"]


async def test_checkout_rechecks_revoked_closing_channel_after_customer_yes(monkeypatch):
    async with setup() as (world, worker):
        actor = elif_actor(worker)
        write = actor.write
        async def revoke_before_hold(action, body, intent):
            if action == "hold":
                revoke = world.event("consent.revoked", actor.lead_id, payload={"channel": "email"})
                worker.api.store.ingest(worker.api.run, [revoke], None, KNOWN)
            return await write(action, body, intent)
        monkeypatch.setattr(actor, "write", revoke_before_hold)
        await actor.run()
        assert world.data["approvals"] and not world.data["holds"] and not world.data["orders"]
        assert not any(p in {"ticket-holds", "orders/confirm"} for _, p, _, _ in world.calls)


@pytest.mark.parametrize("fields,scope", [({"channel": "email"}, "email"), ({"payload": {"channel": "whatsapp"}}, "whatsapp"),
                                         ({}, "all"), ({"scope": "other"}, "all"),
                                         ({"scope": "email", "payload": {"channel": "voice"}}, "all")])
def test_revocation_recovery_for_existing_worker(tmp_path, fields, scope):
    path = tmp_path / "v5.sqlite"
    store = Store(path)
    event = {"event_type": "consent.revoked", "event_id": "c1", "lead_id": "buyer", **fields}
    with store.db:
        store.db.execute("INSERT INTO events VALUES(?,?,?,?,?)", ("run", "c1", "buyer", event["event_type"], json.dumps(event)))
        store.db.execute("PRAGMA user_version=5")
    store.close()
    upgraded = Store(path)
    try:
        assert upgraded.suppressed("run", "buyer") == {scope}
        assert not upgraded.suppressed("other", "buyer") and not upgraded.suppressed("run", "other")
        assert "buyer" in upgraded.wake_signals("run")
    finally:
        upgraded.close()


async def test_sc07_unmodified_seed_stops_without_fabricating_an_order():
    result = await booked_seed_control()
    assert result["initial_stage"] == "booked" and result["writes"] == result["orders"] == 0
    assert not result["meets_official_order_count"]
