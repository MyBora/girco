"""Operator-requested reconciliation of a booked CRM card in an open dev scenario."""
import argparse
import asyncio
from datetime import datetime
import json

from filelock import FileLock

from agent.adapters.sandbox import Sandbox
from agent.config import ROOT, Settings
from agent.core.acceptance import requests_email_details
from agent.core.compliance import BOOKING_CHECK, BOOKING_EMAIL, Context, OPEN_SCENARIOS, path_id, require
from agent.core.models import Lead
from agent.runtime.actor import pages
from agent.runtime.event_loop import collect, current_customer_answer, customer_inbound
from agent.runtime.store import Store


async def latest_reply(api, lid, prompt, wait_seconds):
    until = asyncio.get_running_loop().time() + wait_seconds
    while True:
        pause = await collect(api)
        history = api.store.history(api.run, lid)
        for event in reversed(history):
            if event.get("thread_id") != prompt["thread_id"] or event.get("channel") != prompt["channel"]:
                continue
            msg = customer_inbound(event)
            if msg and type(event.get("sequence")) is int:
                # Recover a prior channel's evidence after a restart. A new email
                # still requires this to be the current answer at dispatch.
                cutoff = event["sequence"]
                at_reply = [e for e in history if type(e.get("sequence")) is not int or e["sequence"] <= cutoff]
                if current_customer_answer(at_reply, msg.get("message_id"), prompt):
                    return msg
        remaining = until - asyncio.get_running_loop().time()
        if remaining <= 0:
            return {}
        await asyncio.sleep(min(pause, remaining))


async def review(api, lid, scenario, wait_seconds=12):
    run = await api.read("runs/current")
    api.run = api.verify_run(run)
    require(run["kind"] == "dev" and any(s.get("id") == scenario and s.get("lead_id") == lid
            and s.get("visibility") == "open" for s in await pages(api, "scenarios")), "Not a matching open dev scenario")
    ctx = Context(Lead.model_validate(await api.read("leads/" + path_id(lid))), "dev",
                  datetime.fromisoformat(run["clock"]["now"]), run["business_version"], {"open_scenario": scenario})

    async def refresh():
        current = await api.read("runs/current")
        api.verify_run(current)
        ctx.now = datetime.fromisoformat(current["clock"]["now"])
        await collect(api)
        ctx.lead = Lead.model_validate(await api.read("leads/" + lid))
        snapshot = await api.read("runs/" + api.run + "/state")
        api.verify_run(snapshot["run"])
        # A truncated view or missing receipt may hide an outstanding transaction.
        quotes = snapshot["quotes"]["items"]
        quote_leads = {r.get("quote_id") or r.get("id"): r.get("lead_id") for r in quotes}
        rows = [r for k in ("orders", "holds", "quotes") for r in snapshot[k]["items"]]
        owners = [r.get("lead_id") or quote_leads.get(r.get("quote_id")) for r in rows]
        ctx.state["booking_discrepancy"] = (
            all(snapshot[k].get("truncated") is False for k in ("orders", "holds", "quotes"))
            and all(owner and owner != lid for owner in owners))

    await refresh()
    orders = await pages(api, "orders", lead_id=lid)
    result = {"run_id": api.run, "lead_id": lid, "deal_stage": ctx.lead.deal_stage, "orders": len(orders)}
    if orders or ctx.lead.deal_stage != "booked" or not ctx.state["booking_discrepancy"]:
        return result
    lang = "en" if ctx.lead.preferred_language.startswith("en") else "tr"
    receipt = await api.write("booking_check", {"lead_id": lid, "channel": "whatsapp", "text": BOOKING_CHECK[lang]},
                              ctx, "missing-receipt-v1", refresh=refresh)
    require(receipt.get("lead_id") == lid and receipt.get("channel") == "whatsapp", "Unexpected service message")
    mid = result["message_id"] = path_id(receipt["message_id"])
    msg = await latest_reply(api, lid, receipt, wait_seconds)
    if msg:
        result.update(reply_id=msg["message_id"], reply=msg["text"])
        if requests_email_details(msg["text"]) and ctx.lead.permissions.email:
            ctx.state.update(service_source=msg["message_id"], service_prompt=receipt)
            subject, text = BOOKING_EMAIL[lang]
            email = await api.write("booking_email", {"lead_id": lid, "channel": "email", "subject": subject, "text": text},
                                    ctx, "missing-receipt-email-" + msg["message_id"], refresh=refresh)
            require(email.get("lead_id") == lid and email.get("channel") == "email", "Unexpected service email")
            result["email_id"] = path_id(email["message_id"])
            answer = await latest_reply(api, lid, email, wait_seconds)
            if answer:
                result.update(email_reply_id=answer["message_id"], email_reply=answer["text"])
    note = "CRM kaydı biletli. Sipariş, rezervasyon ve teklif kayıtlarında bu lead için eşleşme bulunamadı."
    if "reply" in result:
        note += " Kayıt doğrulama sorusuna müşteri yanıtı: " + result["reply"][:600]
    else:
        note += " Müşteriden kayıt doğrulaması istendi."
    if result.get("email_id"):
        note += " İstenen açıklama e-posta ile gönderildi."
    if result.get("email_reply_id"):
        note += " E-posta yanıtı: " + result["email_reply"][:600]
    source = result.get("email_reply_id") or result.get("email_id") or result.get("reply_id") or mid
    activity = await api.write("activity", {"lead_id": lid, "type": "touchpoint", "summary": note},
                               ctx, "booking-review-" + source, refresh=refresh)
    result["activity_id"] = activity.get("activity_id") or activity.get("id")
    return result


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open-scenario", required=True, choices=OPEN_SCENARIOS)
    parser.add_argument("--lead", required=True)
    args = parser.parse_args()
    path = ROOT / ".runtime" / "dev.sqlite"
    with FileLock(str(path) + ".lock", timeout=0):
        db = Store(path)
        api = Sandbox(Settings.load().sandbox_key.get_secret_value(), db)
        try:
            print(json.dumps(await review(api, args.lead, args.open_scenario), ensure_ascii=True, indent=2))
        finally:
            await api.close()
            db.close()


if __name__ == "__main__":
    asyncio.run(main())
