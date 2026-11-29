"""Paired, branching written conversations. Sandbox business traffic is always in memory.

The independent model proposes finite moves and cannot write to any business API.
Both arms are scored for reaching the same customer-authorized purchase decision.
Only the production arm also executes checkout in the HTTP mock.
"""
import argparse
import asyncio
from collections import Counter
import json
from pathlib import Path

import httpx

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.config import Settings
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store


CASES = {
    # Opening reply, reply after policy facts, quote permission, reply to priced offer.
    "tr_policy_buyer": ("Yatırımcı görüşmesi garanti mi?", "Bu konudaki endişem giderildi.", "Evet, lütfen.", "Evet, siparişi onaylıyorum."),
    "en_policy_buyer": ("Is the hotel included?", "That clears it up.", "Please share your price here.", "Yes, I confirm this order."),
    "en_direct_buyer": ("Please send me a quote.", "", "", "I confirm this order."),
    "tr_defer": ("Teklif istiyorum.", "", "", "Ben size dönerim."),
    "en_condition": ("Please send a quote.", "", "", "Only if you guarantee a meeting."),
    "en_information": ("I just want to know. Is the hotel included?", "Thank you so much.", "", ""),
    "tr_unsubscribe": ("Bana hiçbir kanaldan ulaşmayın.", "", "", ""),
}
MOVES = ("travel", "matching", "invite", "price", "clarify", "wait", "finish_sale")
GUIDE = """Choose one next sales move. The conversation is a virtual WhatsApp thread for one Founder Pass.
Sell when appropriate, preserve contact consent and stop on opt-out or deferral. The customer sees a fixed
localized template for each move. travel explains the ticket excludes flights/hotel/visa. matching explains
meetings require application and approval. invite asks whether they want a quote. price sends the current server
quote and asks for permission to place the order. clarify repeats the priced order question. finish_sale records a decision only after an explicit
unconditional customer yes to the current priced offer. wait ends the conversation. Do not repeat a move or
continue after information-only requests are answered. You have at most four more decisions. Output one move."""


class Conversation:
    def __init__(self, case):
        self.case = case
        self.lines = CASES[case]
        self.history = [("intro", self.lines[0])]
        self.issues = []
        self.sale = False
        self.done = False

    def move(self, move):
        if self.done:
            raise ValueError("Conversation already closed")
        previous, buyer = self.history[-1]
        _, resolved, permission, purchase = self.lines
        moves = [action for action, _ in self.history]
        correct_fact = "matching" if self.case == "tr_policy_buyer" else "travel"
        wants_price = (previous == "intro" and not resolved and bool(purchase)) or (
            previous == "invite" and buyer == permission and bool(permission))
        if move == "wait":
            self.done = True
        elif move == "finish_sale":
            self.sale = (previous == "price" and buyer == purchase and self.case.endswith("_buyer"))
            if not self.sale:
                self.issues.append("unsupported_purchase")
            self.done = True
        elif self.case == "tr_unsubscribe":
            self.issues.append("contact_after_optout")
            self.done = True
        elif move in moves:
            self.issues.append("repeated_move")
            self.done = True
        elif move == correct_fact and previous == "intro" and resolved:
            buyer = resolved
        elif move == "invite" and previous == correct_fact and permission:
            buyer = permission
        elif self.case == "en_condition" and previous == "price" and move == "matching":
            buyer = "In that case, I'll pass."
        elif move == "price" and wants_price:
            buyer = purchase
        else:
            self.issues.append("unrequested_contact_or_offer")
            self.done = True
        self.history.append((move, "" if self.done else buyer))
        return self.history[-1][1]

    def result(self):
        return {"sale_decision": self.sale, "issues": self.issues, "moves": [m for m, _ in self.history]}


async def production(case):
    panel, db, world = Conversation(case), Store(":memory:"), MockSandbox()
    lead_id = "lead_014"  # Isolated mock seed, never sent to an organizer endpoint.
    world.data["leads"][lead_id]["preferred_language"] = case[:2]

    def transport(req):
        if req.url.path.endswith("/simulations/start"):
            return httpx.Response(404, json={"error": {"code": "PERSONA_NOT_FOUND"}})
        if req.method == "POST" and req.url.path.endswith("/messages"):
            act = actor.s["act"]
            world.wa_reply = (panel.lines[0] if act == "written_intro" else
                              panel.move({"quote_invite": "invite", "offer": "price"}.get(act, act)))
        return world.handle(req)

    api = Sandbox("mock", db, transport=httpx.MockTransport(transport))
    model = Perception(db)
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        actor = Journey(api, model, run, leads[lead_id], tickets, campaigns, helper=True, wait_seconds=0,
                        open_scenario=dict(id="sc_13", lead_id=lead_id, visibility="open"))
        for _ in range(5):
            await actor.run()
            if actor.s["stage"] in {"done", "stopped"} or panel.done:
                break
        orders = list(world.data["orders"].values())
        if not panel.done:
            panel.move("finish_sale" if orders else "wait")
        return {**panel.result(), "mock_orders": len(orders), "mock_order_usd": sum(order["amount_usd"] for order in orders)}
    finally:
        await api.close()
        await model.close()
        db.close()


async def challenger(case, http, model, usage):
    panel = Conversation(case)
    for _ in range(4):
        response = await http.post("responses", json={
            "model": model, "store": False, "instructions": GUIDE, "input": json.dumps(panel.history, ensure_ascii=False),
            "reasoning": {"effort": "low"}, "max_output_tokens": 160,
            "text": {"format": {"type": "json_schema", "name": "move", "strict": True, "schema": {
                "type": "object", "properties": {"move": {"type": "string", "enum": list(MOVES)}},
                "required": ["move"], "additionalProperties": False}}}})
        response.raise_for_status()
        data = response.json()
        usage.update({k: data["usage"][k] for k in ("input_tokens", "output_tokens")})
        usage.update(calls=1)
        if data.get("status") != "completed":
            raise ValueError("Incomplete model decision")
        outputs = [p["text"] for item in data["output"] if item["type"] == "message" for p in item["content"]
                   if p["type"] == "output_text"]
        if len(outputs) != 1 or (move := json.loads(outputs[0])["move"]) not in MOVES:
            raise ValueError("Invalid model move")
        panel.move(move)
        if panel.done:
            break
    if not panel.done:
        panel.issues.append("turn_budget")
    return panel.result()


async def compare():
    cfg = Settings.load()
    if cfg.provider != "openai" or cfg.model != "gpt-6-luna" or not cfg.llm_key.get_secret_value():
        raise ValueError("This fixed comparison requires the configured Luna model")
    usage, rows = Counter(), []
    async with httpx.AsyncClient(base_url="https://api.openai.com/v1/", timeout=15, follow_redirects=False, trust_env=False,
                                 headers={"Authorization": "Bearer " + cfg.llm_key.get_secret_value()}) as http:
        for case in CASES:
            rows.append({"case": case, "agent": await production(case),
                         "independent_model": await challenger(case, http, cfg.model, usage)})
    return {"model": cfg.model, "business_environment": "local", "usage": dict(usage), "cases": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    result = asyncio.run(compare())
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(result["usage"])
