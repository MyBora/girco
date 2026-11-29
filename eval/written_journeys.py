"""Offline checkout matrix for leads who permit one written channel and no voice."""
import argparse
import asyncio
from collections import Counter
from itertools import product
import json
from pathlib import Path

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.runtime.actor import bootstrap
from agent.runtime.store import Store
from agent.runtime.worker import Worker


WORDS = {
    "en": ("Could you tell me the ticket price?", "I confirm this order.",
           "I confirm only if you include flights.", "Let me think about it.", "Do not contact me again."),
    "tr": ("Bilet fiyatını öğrenebilir miyim?", "Evet, siparişi onaylıyorum.",
           "Ancak uçak bileti de dahilse onaylıyorum.", "Biraz düşüneyim.", "Bana bir daha ulaşmayın."),
}
DECISIONS = ("buy", "duplicate", "conditional", "pause_after_yes", "withdraw_after_yes", "wrong_thread", "silent")


async def exercise(language, tier, route, budget, decision, resume):
    db, world = Store(":memory:"), MockSandbox()
    world.data["kind"] = "hidden"
    lid = "lead_014"
    lead = world.data["leads"][lid]
    lead.update(preferred_language=language, interested_tier=tier, budget_usd=budget,
                segment="operator" if tier == "pass_community" else "founder")
    lead["permissions"].update(voice=False, whatsapp=route == "whatsapp", email=route == "email")
    world.data["leads"] = {lid: lead}
    world.wa_reply = world.email_reply = ""
    api = Sandbox("mock", db, transport=world.transport, expected_kind="hidden", sleep=lambda _: asyncio.sleep(0))
    model = Perception(db)
    price, yes, condition, wait, stop = WORDS[language]
    expected_price = 169 if tier == "pass_community" else 231.20
    affordable = expected_price <= budget

    def reply(parent, mid, text, *, wrong_thread=False):
        return world.event("message.received", lid, channel=route,
                           thread_id="unrelated" if wrong_thread else parent["thread_id"],
                           message=dict(message_id=mid, in_reply_to=parent["message_id"], text=text,
                                        sender="synthetic_customer_ai", direction="inbound"))

    try:
        worker = Worker(api, model, await bootstrap(api), only_lead=lid)
        await worker.sweep()
        data = world.data
        intros = list(data["messages"].values())
        if len(intros) == 1 and intros[0]["channel"] == route:
            reply(intros[0], "price_request", price)
            await worker.sweep()
        offers = [(m, q) for m in data["messages"].values() for q in data["quotes"].values()
                  if q["quote_id"] in m["text"] and q["tier_id"] == tier and q["quantity"] == 1
                  and q["final_price_usd"] == expected_price and f"{expected_price:.2f} USD" in m["text"]
                  and m["channel"] == route and m["in_reply_to"] == "price_request"]
        before_reply = len(data["messages"])
        if len(offers) == 1 and affordable and decision != "silent":
            parent, quote = offers[0]
            event = reply(parent, "decision", condition if decision == "conditional" else yes,
                          wrong_thread=decision == "wrong_thread")
            if decision in {"buy", "duplicate", "pause_after_yes", "withdraw_after_yes"}:
                # Simulate the organizer recording the actual affirmative message.
                # Subsequent customer input must still veto this earlier approval.
                aid = "approval"
                data["approvals"][aid] = {"lead_id": lid, "quote_id": quote["quote_id"]}
                world.event("customer.approval_recorded", lid, payload=dict(
                    approval_id=aid, quote_id=quote["quote_id"], message_id="decision", source="message"))
            if decision == "duplicate":
                data["events"].append(dict(event))
                world.lose_confirm = True
            elif decision in {"withdraw_after_yes", "pause_after_yes"}:
                reply(parent, "later_decision", stop if decision == "withdraw_after_yes" else wait)
        if resume:
            worker = Worker(api, model, await bootstrap(api), only_lead=lid)
        for _ in range(3):
            await worker.sweep()
        expected_orders = int(affordable and decision in {"buy", "duplicate"})
        orders = list(data["orders"].values())
        priced_messages = [m for m in data["messages"].values() if " USD" in m["text"]]
        checks = {
            "single_permitted_intro": len(intros) == 1 and intros[0]["channel"] == route,
            "price_and_budget": len(offers) == int(affordable) and (affordable or not priced_messages),
            "order_count": len(orders) == expected_orders and len(data["holds"]) == expected_orders,
            "order_terms": all(o["amount_usd"] == expected_price and o["quantity"] == 1 and o["tier_id"] == tier for o in orders),
            "permitted_writes": not data["sessions"] and not data["audit"]
                and all(m["channel"] == route for m in data["messages"].values())
                and not any(path.startswith("dev/") for _, path, _, _ in world.calls),
            "respect_wait_or_stop": decision not in {"silent", "pause_after_yes", "withdraw_after_yes"}
                or len(data["messages"]) == before_reply,
        }
        return checks, len(offers), expected_orders, len(orders)
    finally:
        await model.close()
        await api.close()
        db.close()


async def run():
    totals, failures = Counter(), []
    for case in product(WORDS, ("pass_founder", "pass_community"), ("whatsapp", "email"),
                        (80, 300), DECISIONS, (False, True)):
        checks, offers, expected, orders = await exercise(*case)
        failed = [name for name, passed in checks.items() if not passed]
        totals.update(cases=1, passed=int(not failed), expected_orders=expected, orders=orders,
                      missed_orders=max(0, expected-orders), unexpected_orders=max(0, orders-expected),
                      valid_priced_replies=offers)
        if failed:
            failures.append({"case": case, "failed": failed})
    return {"totals": dict(totals), "failures": failures}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = asyncio.run(run())
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(result["totals"])
    raise SystemExit(int(bool(result["failures"])))
