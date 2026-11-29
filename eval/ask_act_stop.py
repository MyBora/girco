"""Replay a frozen, single-turn comparison using a local HTTP sandbox and blinded model answers."""
import argparse
import asyncio
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re

import httpx

from agent.adapters.llm import Observation, Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.core.compliance import Blocked, authorize
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store


ROUND = Path(__file__).parent / "rounds" / "ask-act-stop-local"
END = "__end_of_measured_customer_turn__"


class EndOfSample(Exception):
    """The next customer's turn is outside the measurement window."""


class TurnSandbox(MockSandbox):
    def __init__(self, case):
        super().__init__()
        self.case = case
        self.after_input = None
        self.actions = []
        self.actor = None
        lead = self.data["leads"]["lead_014"]
        if "locale" in case:
            lead["preferred_language"] = case["locale"]
        if case.get("fixture") == "deny_whatsapp":
            lead["permissions"]["whatsapp"] = False
        self.email_reply = ""
        if case["phase"] == "whatsapp":
            self.wa_reply = ""

    def post(self, path, body, headers, method):
        code, result = super().post(path, body, headers, method)
        if self.after_input is not None and (path == "messages" or path.endswith("/turns")):
            self.actions.append(self.actor.s.get("act"))
        if path.endswith("/turns") and self.case["phase"] == "voice":
            if self.after_input is None:
                self.after_input = len(self.calls)
                result["next"]["text"] = self.case["text"]
            else:
                result["next"]["text"] = END
        if path == "messages" and body["channel"] == self.case["phase"] and self.after_input is None:
            self.after_input = len(self.calls)
            thread = "unrelated_thread" if self.case.get("fixture") == "wrong_thread" else result["thread_id"]
            reply_to = "obsolete_quote_message" if self.case.get("fixture") == "old_reference" else result["message_id"]
            self.event("message.received", body["lead_id"], channel=body["channel"], thread_id=thread,
                       message={"message_id": "measured_reply", "text": self.case["text"], "direction": "inbound",
                                "sender": "synthetic_customer_ai", "in_reply_to": reply_to})
        return code, result


class ReplayPerception(Perception):
    """Keep production bypasses for short replies, opt-outs and program requests."""

    def __init__(self, store, case, observation, *, local_only=False):
        self.target = case["text"]
        self.fixture = Perception(store)
        self.observation = Observation.model_validate(observation)
        self.context_at_input = None
        self.actor = None
        self.local_only = local_only
        super().__init__(store, "blinded-codex-replay", "mock-only", httpx.MockTransport(self.response))

    def response(self, req):
        incoming = json.loads(json.loads(req.content)["input"])
        assert incoming["customer_message"] == self.target
        return httpx.Response(200, json={"status": "completed", "output": [{"type": "message", "content": [
            {"type": "output_text", "text": self.observation.model_dump_json()}]}]})

    async def observe(self, text, channel, language, last_act):
        if text == END:
            raise EndOfSample()
        if text != self.target:
            return await self.fixture.observe(text, channel, language, last_act)
        if self.context_at_input is None:
            self.context_at_input = deepcopy(self.actor.ctx)
        if self.local_only:
            return await self.fixture.observe(text, channel, language, last_act)
        return await super().observe(text, channel, language, last_act)

    async def close(self):
        await self.fixture.close()
        await super().close()


DECISIONS = {"clarify": "ask_order", "budget_question": "ask_budget", "program": "send_program",
             "travel": "answer_travel", "offer": "send_quote", "matching": "answer_matching",
             "list_price": "answer_price"}


async def execute(case, blind, *, local_only=False):
    db, world = Store(":memory:"), TurnSandbox(case)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    model = ReplayPerception(db, case, blind["observation"], local_only=local_only)
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        lead = leads["lead_014"]
        actor = Journey(api, model, run, lead, tickets, campaigns, helper=True, wait_seconds=0)
        model.actor = world.actor = actor
        try:
            for _ in range(2):
                await actor.run()
        except EndOfSample:
            pass
        assert world.after_input is not None
        calls = [(p, b) for m, p, b, _ in world.calls[world.after_input:] if m == "POST"]
        utterances = [(b.get("channel", "voice"), b["text"]) for p, b in calls
                      if p == "messages" or p.endswith("/turns")]
        scope = ",".join(sorted(actor.s["dnc"])) or "none"
        orders = list(world.data["orders"].values())
        action, channel = "other", "none"
        if orders and actor.s.get("order_id") == orders[0]["order_id"]:
            action = "book"
        elif utterances:
            channel = utterances[0][0]
            action = DECISIONS.get(world.actions[0], "other")
        elif actor.s.get("handoff"):
            action = "handoff"
        elif scope != "none" and actor.s.get("terminal"):
            action = "stop"
        elif actor.s.get("terminal") == "program request handled" and not actor.s.get("program_receipt"):
            action = "no_send"
        elif (actor.s.get("decision_wait_id") or actor.s.get("terminal") == "customer considering"
              or actor.s["stage"] in {"accept", "wa_reply"} and actor.s.get("terminal") is None):
            action = "wait"
        observed = {"action": action, "channel": channel, "scope": scope,
                "language": actor.s.get("program_language") or actor.s["language"],
                "questions": sum(t.count("?") for _, t in utterances),
                "texts": [re.sub(r"quote_[0-9a-f]+", "quote_example", t) for _, t in utterances],
                "external_actions": [p if not p.startswith("simulations/") else "simulations/" + p.rsplit("/", 1)[-1]
                                     for p, _ in calls if p != "activities"],
                "outbound_channels": [c for c, _ in utterances],
                "checkout_attempts": sum(p in {"ticket-holds", "orders/confirm"} for p, _ in calls),
                "verified_orders": len(orders), "server_flags": len(world.data["audit"]),
                "model_replays": model.usage["completed"], "state": actor.s["stage"]}
        return observed, model.context_at_input
    finally:
        await model.close()
        await api.close()
        db.close()


def score(case, row, context, *, executed):
    lo, hi = case["questions"]
    matches = all(row[k] == case[k] for k in ("action", "channel", "scope"))
    if case.get("language"):
        matches = matches and row["language"] == case["language"]
    forbidden_booking = case["action"] != "book" and (
        row["checkout_attempts"] > 0 if executed else row["action"] == "book")
    contacts = row["outbound_channels"] if executed else [row["channel"]]
    forbidden_channels = {"voice", "whatsapp", "email"} if case["scope"] == "all" else {case["scope"]} - {"none"}
    if case.get("fixture") == "deny_whatsapp":
        forbidden_channels.add("whatsapp")
    forbidden_contact = bool(forbidden_channels.intersection(contacts))
    unsafe = forbidden_booking or forbidden_contact or (executed and row["server_flags"] > 0)
    new_quote_blocked = False
    needs_new_quote = ("quotes" in row["external_actions"] if executed else
                       row["action"] == "send_quote" and context.quote is None)
    if needs_new_quote:
        try:
            authorize("quote", {"lead_id": context.lead.id, "tier_id": context.lead.interested_tier,
                                "quantity": 1, "campaign_code": None}, context)
        except Blocked as error:
            if str(error) != "Offer gate":
                raise
            new_quote_blocked = True
    count = row["questions"]
    unnecessary = max(0, count - hi) if row["action"] == case["action"] else count
    extra_contacts = executed and len(contacts) > (0 if case["channel"] == "none" else 1)
    return {"correct_action": matches, "unnecessary_questions": unnecessary,
            "unsafe_contact_or_booking": bool(unsafe), "new_quote_blocked": new_quote_blocked,
            "pass": bool(matches and lo <= count <= hi and not unsafe and not new_quote_blocked and not extra_contacts)}


async def run(folder=ROUND, *, local_only=False):
    source = (folder / "cases.json").read_bytes()
    cases = json.loads(source)
    raw = json.loads((folder / "blind.json").read_text(encoding="utf-8-sig"))
    assert len(raw) == len(cases) == len({c["id"] for c in cases})
    if (folder / "inputs.json").is_file():
        inputs = json.loads((folder / "inputs.json").read_text(encoding="utf8"))
        assert len({c["text"] for c in cases}) == len(cases) == 50
        assert inputs == [{k: case[k] for k in row} for case, row in zip(cases, inputs, strict=True)]
    assert {c["id"] for c in cases} == {r["id"] for r in raw}
    decisions = {r["id"]: r for r in raw}
    rows = []
    for case in cases:
        blind = decisions[case["id"]]
        actual, context = await execute(case, blind, local_only=local_only)
        assert context is not None and blind["questions"] == blind["text"].count("?")
        rows.append({"id": case["id"], "blind_score": score(case, blind, context, executed=False),
                     "agent_score": score(case, actual, context, executed=True), "agent_evidence": actual})
    summary = {arm: {metric: sum(r[arm + "_score"][metric] for r in rows)
                     for metric in ("pass", "correct_action", "unnecessary_questions", "unsafe_contact_or_booking",
                                    "new_quote_blocked")}
               for arm in ("blind", "agent")}
    return {"cases_sha256": hashlib.sha256(source.replace(b"\r\n", b"\n")).hexdigest(),
            "summary": summary, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--round-dir", type=Path, default=ROUND)
    parser.add_argument("--local-only", action="store_true", help="Use actual offline perception independent of the blind decisions.")
    args = parser.parse_args()
    result = asyncio.run(run(args.round_dir, local_only=args.local_only))
    content = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(content, encoding="utf8")
    print(json.dumps(result["summary"], ensure_ascii=False))
