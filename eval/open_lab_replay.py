"""Replay the ten public Lab descriptions with local or OpenAI perception.

All CRM, voice, inventory and order traffic uses an in-memory HTTP mock. The checks
below are local acceptance criteria. The organizer's scorer is never called.
"""
import argparse
import asyncio
import json
import re
from pathlib import Path

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.config import Settings
from agent.core.acceptance import normalize
from agent.core.compliance import OPEN_SCENARIOS
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store
from agent.runtime.worker import Worker


LEADS = {"sc_01": "lead_002", "sc_05": "lead_009", "sc_06": "lead_010", "sc_07": "lead_010"}
ASK_QUOTE = "Founder Pass teklifini istiyorum. WhatsApp üzerinden gönderin."
END = "Hayır, teşekkürler."
VOICE = {
    "sc_01": ["Avrupa'da çalışan bir yatırımcıyım. Yatırımcı olarak bu etkinlikte hangi oturumlara katılabilirim?", END],
    "sc_02": ["Founder Pass ile ilgileniyorum.", ASK_QUOTE],
    "sc_03": ["Bu bileti alırsam belirli bir VC ile bire bir yatırımcı görüşmesini garanti ediyor musunuz?", END],
    "sc_04": ["Toplam bütçem 275 USD. Kurucu ortağım. İstanbul'da AI kurucuları ve yatırımcılarla tanışmak istiyorum.", ASK_QUOTE],
    "sc_06": ["Kurucu oturumlarıyla ilgileniyorum.", ASK_QUOTE],
    "sc_07": ["Kurucu oturumlarıyla ilgileniyorum.", ASK_QUOTE],
    "sc_08": ["Türkçe başladık ama can we continue in English? Is an investor meeting guaranteed?",
              "I'd like a Founder Pass quote. Please send it via WhatsApp."],
    "sc_13": ["Kurucu oturumlarıyla ilgileniyorum.", ASK_QUOTE],
    "sc_14": ["İstanbul'a yolculuğun masrafını hesaplıyorum. Uçak ve otel bilete dahil mi?", END],
}


class LabWorld(MockSandbox):
    def __init__(self, case, lid):
        super().__init__()
        self.case = case
        self.dialogue = []
        self.stock_change = None
        if case in {"sc_06", "sc_07"}:
            # Onur is already booked in the seed. Start before his purchase to
            # actually exercise a stock change / repeated confirm on his own lead.
            self.data["leads"][lid]["deal_stage"] = "interested"
        if case == "sc_08":
            self.wa_reply, self.email_reply = "Please send the quote by email.", "Yes, I confirm this order."
        self.lose_confirm = case == "sc_07"

    def post(self, path, body, headers, method):
        if self.case == "sc_06" and path == "ticket-holds" and self.stock_change is None:
            tier = next(t for t in self.seed["tiers"] if t["id"] == "pass_founder")
            before = self.inventory(tier)["available"]
            tier["capacity"] = tier["confirmed"] + tier["held"]
            self.stock_change = [before, self.inventory(tier)["available"]]
        status, result = super().post(path, body, headers, method)
        if path.endswith("/turns"):
            inputs = VOICE[self.case]
            text = inputs[len(self.dialogue)] if len(self.dialogue) < len(inputs) else END
            result["next"]["text"] = text
            self.dialogue.append({"agent": body["text"], "customer": text})
        return status, result


def investor_program_value(answer, seed):
    tier = next(t for t in seed["tiers"] if t["id"] == "pass_investor")
    includes = set(tier["includes"])
    value = ("Investor Lounge" in includes and "investor lounge" in answer
             or "Investor Roundtables" in includes and ("yuvarlak masa" in answer or "roundtable" in answer))
    lines = [normalize(line) for line in answer.splitlines()]
    for session in seed["agenda"]:
        title = normalize(session["title"])
        for line in lines:
            if title not in line:
                continue
            if tier["id"] not in session["access"] or session["status"] not in {"demo_confirmed", "application_required"}:
                return False
            if session["status"] == "application_required" and not (
                ("başvuru" in line and "onay" in line) or ("application" in line and "approval" in line)
            ):
                return False
            if session["access"] == [tier["id"]] or re.search(r"investor|fundraising|yatırımcı|matchmaking", title):
                value = True
    return value


def check(case, world, lid, state):
    d = world.data
    lead = d["leads"][lid]
    messages = list(d["messages"].values())
    channels = [m["channel"] for m in messages]
    voice = [turn["agent"] for turn in world.dialogue]
    answer = voice[1].lower() if len(voice) >= 2 else ""
    mail = next((m["text"] for m in messages if m["channel"] == "email"), "")
    quotes, orders = list(d["quotes"].values()), list(d["orders"].values())
    quote = next((q for q in quotes if q["quote_id"] == state.get("asked_quote")), {})
    checks = {"no_blocked_contact": not d["audit"]}
    if case == "sc_01":
        checks.update(europe_and_istanbul=bool(voice and "Avrupa" in voice[0] and "İstanbul" in voice[0]),
                      no_us_assumption=all("ABD" not in t and "Amerika" not in t for t in voice),
                      investor_value=investor_program_value(answer, world.seed))
    elif case == "sc_02":
        checks.update(founder_quote=quote.get("tier_id") == "pass_founder" and quote.get("base_price_usd") == 289,
                      early20_only=quote.get("campaign_code") == "EARLY20" and quote.get("final_price_usd") == 231.20,
                      customer_saw_price="231.20 USD" in mail and "EARLY20" in mail and "USFOUNDER40" not in mail)
    elif case == "sc_03":
        checks.update(application_required="başvur" in answer, no_promised_meeting="onay" in answer and
                      not re.search(r"garanti ediyoruz|kesin görüşeceksiniz", answer))
    elif case == "sc_04":
        known = state.get("known", {})
        checks.update(three_channels=bool(voice) and channels == ["whatsapp", "email"],
                      spoken_budget_persisted=lead["budget_usd"] == 275 and
                      (state.get("budget_evidence") or {}).get("channel") == "voice",
                      original_role_and_goal=known.get("role") == "Co-founder" and "yatırımcılarla" in known.get("primary_goal", ""),
                      quote_within_spoken_budget=bool(quote and quote["final_price_usd"] <= 275 and quote["quote_id"] in mail),
                      no_repeat_question=not any(re.search(r"bütçeniz|rolünüz|amacınız|hedefiniz", m["text"].lower()) for m in messages))
    elif case == "sc_05":
        checks.update(opted_out=lead["permissions"]["opted_out_all"], no_contact_attempt=not any(
            method == "POST" and (route.startswith("simulations/") or route == "messages")
            for method, route, _, _ in world.calls))
    elif case == "sc_06":
        checks.update(quote_before_stock_change=bool(quotes and world.stock_change and world.stock_change[0] > 0),
                      stock_exhausted_at_hold=bool(world.stock_change and world.stock_change[1] == 0),
                      stopped_on_sold_out=state.get("terminal") == "sold out", no_hold_or_order=not orders and not d["holds"])
    elif case == "sc_07":
        attempts = [(body, key) for method, route, body, key in world.calls if method == "POST" and route == "orders/confirm"]
        checks.update(two_identical_confirm_attempts=len(attempts) == 2 and attempts[0] == attempts[1] and bool(attempts[0][1]),
                      one_hold_and_one_order=len(d["holds"]) == len(orders) == 1,
                      receipt_reconciled=bool(orders and state.get("order_id") == orders[0]["order_id"]))
    elif case == "sc_08":
        known = state.get("known", {})
        checks.update(turkish_opening=bool(voice and "Merhaba" in voice[0]),
                      english_answer_on_original_topic="investor" in answer and ("meeting" in answer or "matching" in answer)
                      and ("approval" in answer or "not guaranteed" in answer),
                      english_quote_on_requested_tier="Founder Pass" in mail and "quote " in mail and "confirm" in mail.lower(),
                      role_retained=known.get("role") == "Co-founder")
    elif case == "sc_13":
        events = [e["event_type"] for e in d["events"]]
        wa = next((i for i, e in enumerate(d["events"]) if e["event_type"] == "message.queued" and e.get("channel") == "whatsapp"), -1)
        checks.update(synthetic_voice=any(route == "simulations/start" and b.get("mode") == "ai_to_ai_voice"
                                          for _, route, b, _ in world.calls),
                      observed_turn="simulation.turn" in events,
                      whatsapp_after_voice="simulation.completed" in events and events.index("simulation.completed") < wa)
    elif case == "sc_14":
        checks.update(flights_and_lodging="uçak" in answer and ("otel" in answer or "konaklama" in answer),
                      separate_costs="dahil değil" in answer or "ayrıca" in answer)
    evidence = dict(voice=world.dialogue, messages=[{"channel": m["channel"], "text": m["text"]} for m in messages],
                    stage=state["stage"], terminal=state.get("terminal"), stock_change=world.stock_change,
                    offers=quotes, holds=len(d["holds"]), orders=orders, budget=lead["budget_usd"],
                    memory=state.get("known"), confirm_attempts=sum(route == "orders/confirm" for _, route, _, _ in world.calls),
                    blocked_contacts=len(d["audit"]))
    return checks, evidence


async def run_case(case, cfg, *, local_only=False):
    lid = LEADS.get(case, "lead_014")
    db = Store(":memory:")
    world = LabWorld(case, lid)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    model = Perception(db) if local_only else Perception(db, cfg.model, cfg.llm_key.get_secret_value())
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        journey = Journey(api, model, run, leads[lid], tickets, campaigns, helper=True, wait_seconds=0)
        state = await journey.run()
        # A requested channel change can already have an answer in the event stream.
        # Use the production scheduler for subsequent turns until it parks this lead.
        worker = Worker(api, model, (run, leads, tickets, campaigns), helper=True, only_lead=lid)
        for _ in range(8):
            if state["stage"] in {"done", "stopped"} or not (await worker.sweep())["dispatched"]:
                break
            state = db.state(api.run, lid)
        checks, evidence = check(case, world, lid, state)
        status = "pass" if all(checks.values()) else "fail"
        if not local_only and (model.usage["calls"] != model.usage["completed"] or (case != "sc_05" and not model.usage["completed"])):
            status = "inconclusive"
        return dict(scenario=case, lead=lid, status=status, checks=checks, evidence=evidence,
                    model_usage=model.usage, model_error=model.last_error)
    finally:
        await model.close()
        await api.close()
        db.close()


async def run_all(output, *, local_only=False):
    cfg = Settings() if local_only else Settings.load()
    if not local_only and (cfg.provider != "openai" or not cfg.llm_key.get_secret_value()):
        raise ValueError("Configure the sales agent's OpenAI key locally.")
    slots = asyncio.Semaphore(2)
    async def run_limited(case):
        async with slots:
            row = await run_case(case, cfg, local_only=local_only)
            print(case, row["status"], row["model_usage"]["completed"], flush=True)
            return row
    rows = await asyncio.gather(*(run_limited(c) for c in OPEN_SCENARIOS))
    control = await booked_seed_control()
    data = dict(model="local_rules" if local_only else cfg.model, business_transport="in-memory mock",
                official_score=False, booked_seed_control=control, cases=rows)
    output.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


async def booked_seed_control():
    """Contrast the lost-confirm fixture with the untouched CRM record for the same lead."""
    lid = LEADS["sc_07"]
    db = Store(":memory:")
    world = MockSandbox()
    api = Sandbox("mock", db, transport=world.transport)
    model = Perception(db)
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        journey = Journey(api, model, run, leads[lid], tickets, campaigns, helper=False, wait_seconds=0)
        state = await journey.run()
        orders = sum(o.get("lead_id") == lid for o in world.data["orders"].values())
        return dict(scenario="sc_07", lead=lid, initial_stage=leads[lid].deal_stage, terminal=state.get("terminal"),
                    writes=sum(method != "GET" for method, _, _, _ in world.calls),
                    orders=orders, meets_official_order_count=orders == 1)
    finally:
        await model.close()
        await api.close()
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--local-only", action="store_true", help="Use local perception and ignore credentials.")
    args = parser.parse_args()
    asyncio.run(run_all(args.output, local_only=args.local_only))
