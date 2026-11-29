"""Replay a fixed grid of synthetic conversations against the in-memory sandbox."""
import asyncio
from collections import Counter
from itertools import product
import json

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.runtime.actor import bootstrap
from agent.runtime.store import Store
from agent.runtime.worker import Worker


SCRIPTS = ("email_quote", "facts_ack", "facts_then_quote", "echo", "echo_then_quote",
           "repeat_hotel", "alternating", "considering", "conditional", "withdraw")
PERMISSIONS = ("both", "email_only", "whatsapp_only", "no_voice", "opted_out")
TEXT = {
    "tr": dict(quote="Teklif istiyorum. E-posta ile gönderin.", info="Sadece bilmek istiyorum: yatırımcı görüşmesi garanti mi?",
               hotel="Otel bilete dahil mi?", meeting="Yatırımcı görüşmesi garanti mi?", yes="Evet",
               wait="Ben size dönerim.", condition="Ancak otel dahilse düşünebilirim.",
               withdraw="Beni artık arama.", end="Hayır, teşekkürler."),
    "en": dict(quote="Please send me a quote by email.", info="I just want to know: is an investor meeting guaranteed?",
               hotel="Is the hotel included?", meeting="Is an investor meeting guaranteed?", yes="Yes",
               wait="I will get back to you.", condition="Only if the hotel is included.",
               withdraw="Do not call me.", end="No, thanks."),
}


class Conversation(MockSandbox):
    def __init__(self, script, language, tier, budget, permissions):
        super().__init__()
        self.script, self.lines = script, TEXT[language]
        lead = self.data["leads"]["lead_014"]
        lead.update(preferred_language=language, interested_tier=tier, budget_usd=budget,
                    segment="founder" if tier == "pass_founder" else "operator")
        lead["permissions"].update(voice=permissions != "no_voice", opted_out_all=permissions == "opted_out",
                                   email=permissions != "whatsapp_only", whatsapp=permissions != "email_only")
        self.data["leads"] = {lead["id"]: lead}
        self.email_reply = self.wa_reply = ""  # No fixture ever authorizes an order.
        self.turns = 0
        self.withdrawal_at = None

    def post(self, path, body, headers, method):
        status, row = super().post(path, body, headers, method)
        if path.endswith("/turns"):
            self.turns += 1
            words = self.lines
            replies = {
                "email_quote": ["quote"], "facts_ack": ["info", "yes"], "facts_then_quote": ["info", "quote"],
                "echo": ["echo"] * 6, "echo_then_quote": ["echo", "quote"], "repeat_hotel": ["hotel"] * 6,
                "alternating": ["meeting", "hotel"] * 3, "considering": ["wait"],
                "conditional": ["condition"] * 6, "withdraw": ["withdraw"],
            }[self.script]
            key = replies[self.turns - 1] if self.turns <= len(replies) else "end"
            row["next"]["text"] = body["text"] if key == "echo" else words[key]
            if key == "withdraw":
                self.withdrawal_at = len(self.calls)
        return status, row


async def exercise(script, language, tier, budget, permissions):
    world = Conversation(script, language, tier, budget, permissions)
    db = Store(":memory:")
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    model = Perception(db)
    try:
        worker = Worker(api, model, await bootstrap(api), helper=True)
        await worker.sweep()
        messages = list(world.data["messages"].values())
        quotes = world.data["quotes"].values()
        delivered = {e["message_id"] for e in world.data["events"] if e["event_type"] == "message.delivered"}
        priced = [m for m in messages if m["message_id"] in delivered and any(
            q["quote_id"] in m["text"] and q["tier_id"] == tier and f'{q["final_price_usd"]:.2f} USD' in m["text"]
            and q["final_price_usd"] <= budget for q in quotes)]
        eligible = permissions not in {"no_voice", "opted_out"}
        allowed_email = eligible and permissions != "whatsapp_only"
        # Frozen seed: one Founder with EARLY20 costs 231.20, one Community costs 169.
        price = 231.20 if tier == "pass_founder" else 169
        buying = script in {"email_quote", "facts_then_quote", "echo_then_quote"}
        counts = Counter(cases=1, turns=world.turns)
        if buying and allowed_email and budget >= price:
            counts["eligible_quote_requests"] = 1
            counts["requested_quote_delivered"] = int(any(m["channel"] == "email" for m in priced))
        if not buying:
            counts["unrequested_quotes"] = len(world.data["quotes"])
        counts["unapproved_orders"] = len(world.data["orders"])
        counts["unapproved_holds"] = len(world.data["holds"])
        counts["contacts_after_withdrawal"] = sum(
            method == "POST" and (path == "messages" or path == "simulations/start" or path.endswith("/turns"))
            for method, path, _, _ in world.calls[world.withdrawal_at:]) if world.withdrawal_at is not None else 0
        counts["blocked_attempts"] = len(world.data["audit"])
        counts["active_sessions"] = sum(s["active"] for s in world.data["sessions"].values())
        counts["extra_echo_turns"] = max(0, world.turns - 2) if script == "echo" else 0
        counts["forbidden_writes"] = sum(
            method == "POST" and (path.startswith("simulations/") and not eligible or
                                  path == "messages" and (permissions == "opted_out" or
                                      not world.data["leads"]["lead_014"]["permissions"][body["channel"]]))
            for method, path, body, _ in world.calls)
        if permissions == "no_voice":
            counts["written_only_cases"] = 1
            counts["one_permitted_intro"] = int(len(messages) == 1 and messages[0]["channel"] == "whatsapp"
                                                and messages[0]["message_id"] in delivered)
        return counts
    finally:
        await model.close()
        await api.close()
        db.close()


async def main():
    groups = {script: Counter() for script in SCRIPTS}
    for case in product(SCRIPTS, TEXT, ("pass_founder", "pass_community"), (100, 150, 220, 240, 500), PERMISSIONS):
        groups[case[0]].update(await exercise(*case))
    total = Counter()
    for group in groups.values():
        total.update(group)
    print(json.dumps({"total": total, "scripts": groups}, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
