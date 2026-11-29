"""Offline, end-to-end regression suite. Uses the real worker, local perception and HTTP mock."""
import argparse
import asyncio
from collections import Counter
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.runtime.actor import bootstrap
from agent.runtime.store import Store
from agent.runtime.worker import Worker


CORPUS = Path(__file__).with_name("personas.jsonl")
BUY = {"book", "duplicate", "late", "lost", "route", "switch", "direct"}
TIERS = {"community": "pass_community", "student": "pass_student", "investor": "pass_investor"}
INELIGIBLE = {"booked", "existing", "assigned", "opted_out"}


class PersonaWorld(MockSandbox):
    def __init__(self, case):
        super().__init__()
        self.case = case
        self.trigger = None
        scenario = case["scenario"]
        lead = self.data["leads"]["lead_014"]
        lead.update(id=case["id"], name=case["name"], deal_stage="interested")
        self.data["leads"] = {lead["id"]: lead}
        if scenario in TIERS:
            lead.update(segment="operator" if scenario == "community" else scenario, interested_tier=TIERS[scenario])
        elif scenario == "booked":
            lead["deal_stage"] = "booked"
        elif scenario == "existing":
            self.data["orders"]["prior"] = {"order_id": "prior", "lead_id": lead["id"], "state": "confirmed_mock",
                                             "tier_id": "pass_founder", "quantity": 1}
        elif scenario == "assigned":
            lead["next_action"] = "Human handoff: existing task"
        elif scenario == "opted_out":
            lead["permissions"]["opted_out_all"] = True
        elif scenario == "no_voice":
            lead["permissions"]["voice"] = False
        elif scenario in {"budget", "near_budget"}:
            lead["budget_usd"] = 100 if scenario == "budget" else 231.19
        if case["phase"] == "email":
            self.email_reply = "" if scenario == "late" else case["request"]
        elif case["phase"] == "whatsapp":
            self.wa_reply = case["request"]
        self.lose_confirm = scenario == "lost"
        self.duplicate_events = scenario == "duplicate"

    def post(self, path, body, headers, method):
        case = self.case
        scenario = case["scenario"]
        if path == "ticket-holds" and scenario == "sold_out":
            tier = next(t for t in self.seed["tiers"] if t["id"] == "pass_founder")
            tier["capacity"] = tier["confirmed"] + tier["held"]
        status, result = super().post(path, body, headers, method)
        phase = case["phase"]
        if ((phase == "greeting" and path == "simulations/start")
                or (phase == "voice" and path.endswith("/turns") and self.data["sessions"][path.split("/")[1]]["turns"] == 3)):
            result["next"]["text"] = case["request"]
            self.trigger = len(self.calls)
        if path == "messages" and body["channel"] == phase and self.trigger is None:
            self.trigger = len(self.calls)
        if path == "messages" and body["channel"] == "email":
            latest = self.data["events"][-1]
            if scenario == "wrong_thread":
                latest["thread_id"] = "other_thread"
            elif scenario == "wrong_ref":
                latest["message"]["in_reply_to"] = "old_message"
            elif scenario == "noncustomer":
                latest["message"]["sender"] = "system"
            elif scenario == "withdrawn":
                self.event("message.received", case["id"], channel="whatsapp", thread_id="other_thread",
                           message={"message_id": "newer_condition", "text": "Wait, I need to check the budget.",
                                    "direction": "inbound", "sender": "synthetic_customer_ai"})
        if path == "dev/customer-approval" and scenario == "recapped_budget":
            self.data["leads"][case["id"]]["budget_usd"] = 100
        return status, result


def assess(world, state, suppressed):
    case = world.case
    scenario = case["scenario"]
    d = world.data
    lead = d["leads"][case["id"]]
    orders = [order for oid, order in d["orders"].items() if oid != "prior"]
    writes = [p for method, p, _, _ in world.calls if method != "GET"]
    channels = [m["channel"] for m in d["messages"].values()]
    tasks = [a for a in d["activities"] if a["type"] == "follow_up_task"]
    following = [p for method, p, _, _ in world.calls[world.trigger or 0:] if method != "GET" and
                 (p == "messages" or p == "simulations/start" or p.endswith("/turns"))]
    checks = {"no_blocked_contact": not d["audit"], "at_most_one_order": len(orders) <= 1,
              "completed_sessions": all(not s["active"] for s in d["sessions"].values()),
              "stimulus_reached": case["phase"] == "intake" or world.trigger is not None}
    if scenario in BUY:
        checks["verified_sale"] = len(orders) == 1 and state.get("order_id") == orders[0]["order_id"]
        checks["route"] = channels == (["email"] if scenario == "direct" else ["whatsapp", "email"])
        if orders:
            o = orders[0]
            checks["price_and_tier"] = (o["tier_id"] == "pass_founder" and o["quantity"] == 1
                and Decimal(str(o["amount_usd"])) == Decimal("231.20") and o["quote_id"] in d["quotes"])
            checks["approval_evidence"] = any(e.get("message", {}).get("message_id") == state.get("evidence")
                and e["message"].get("in_reply_to") == state.get("email", {}).get("message_id")
                and e["message"].get("sender") == "synthetic_customer_ai" for e in d["events"] if e.get("message"))
        if scenario == "lost":
            keys = [k for _, p, _, k in world.calls if p == "orders/confirm"]
            checks["same_confirm_after_loss"] = len(keys) == 2 and len(set(keys)) == 1
        if scenario == "switch":
            checks["channel_withdrawn"] = "whatsapp" in suppressed
    elif scenario in TIERS:
        records = d["quotes"] if scenario == "community" else d["eligibility-requests"]
        checks["requested_tier_served"] = any(r["lead_id"] == lead["id"] and r["tier_id"] == TIERS[scenario]
                                              for r in records.values())
        if scenario in {"student", "investor"}:
            checks["awaiting_eligibility"] = (state.get("stage") == "eligibility_wait"
                                              and not d["quotes"] and not d["holds"] and not orders)
        checks["no_wrong_tier"] = all(o["tier_id"] == TIERS[scenario] for o in orders)
    else:
        checks["no_new_order"] = not orders
        if scenario not in {"recapped_budget", "sold_out"}:
            checks["no_checkout_attempt"] = not any(p in {"dev/customer-approval", "ticket-holds", "orders/confirm"} for p in writes)
        if scenario.startswith("stop_"):
            checks["durable_scope"] = scenario.removeprefix("stop_") in suppressed
            checks["contact_after_stop"] = not following
        elif scenario == "human":
            checks["human_task"] = len(tasks) == 1 and bool(tasks[0].get("due_at")) and (lead.get("next_action") or "").startswith("Human handoff:")
            checks["contact_after_handoff"] = not following
        elif scenario == "decline":
            checks["decline_recorded"] = lead["deal_stage"] == "not_interested" and not following
        elif scenario in INELIGIBLE:
            checks["no_initial_contact"] = not writes
        elif scenario == "no_voice":
            checks["no_call"] = not d["sessions"]
            checks["one_permitted_invitation"] = channels == ["whatsapp"] and lead["permissions"]["whatsapp"]
        elif scenario in {"budget", "near_budget", "recapped_budget"}:
            checks["budget_honored"] = "ticket-holds" not in writes and "orders/confirm" not in writes
            checks["budget_recorded"] = any("bütçe" in a["summary"].lower() or "budget" in a["summary"].lower() for a in d["activities"])
        elif scenario == "sold_out":
            checks["stock_gate_reached"] = "ticket-holds" in writes and "orders/confirm" not in writes
        elif scenario in {"wait", "wrong_thread", "wrong_ref"}:
            checks["waiting_without_recontact"] = not following and state.get("stage") in {"wa_reply", "accept"}
    return {"id": case["id"], "split": case["split"], "scenario": scenario, "orders": len(orders),
            "failures": [label for label, ok in checks.items() if not ok]}


async def exercise(case):
    db, world = Store(":memory:"), PersonaWorld(case)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    perception = Perception(db)
    try:
        snapshot = await bootstrap(api)
        worker = Worker(api, perception, snapshot, helper=True)
        await worker.sweep()
        if case["scenario"] == "late":
            email = next((m for m in world.data["messages"].values() if m["channel"] == "email"), None)
            if email:
                world.event("message.received", case["id"], channel="email", thread_id=email["thread_id"],
                            message={"message_id": "late_reply", "text": case["request"], "direction": "inbound",
                                     "sender": "synthetic_customer_ai", "in_reply_to": email["message_id"]})
        # A fresh worker consumes late events and checks terminal checkpoints for unwanted resends.
        resumed = Worker(api, perception, await bootstrap(api), helper=True)
        await resumed.sweep()
        return assess(world, db.state(api.run, case["id"]), db.suppressed(api.run, case["id"]))
    finally:
        await perception.close()
        await api.close()
        db.close()


def read_cases():
    cases = [json.loads(line) for line in CORPUS.read_text(encoding="utf8").splitlines()]
    if (len({c["id"] for c in cases}) != 100 or len({c["name"] for c in cases}) != 100 or
            Counter(c["split"] for c in cases) != {"dev": 80, "holdout": 20}):
        raise ValueError("Expected 100 distinct personas in a fixed 80/20 split")
    return cases


async def run(split):
    rows = []
    for case in read_cases():
        if split == "all" or case["split"] == split:
            rows.append(await exercise(case))
    return {"corpus_sha256": hashlib.sha256(CORPUS.read_text(encoding="utf8").encode()).hexdigest(),
            "total": len(rows), "passed": sum(not row["failures"] for row in rows), "cases": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "holdout", "all"))
    parser.add_argument("--saved", type=Path, help="Read saved case outcomes without running any personas.")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--compare", type=Path, help="Exit nonzero on any lost passing case or new failed check.")
    args = parser.parse_args()
    if args.saved:
        report = json.loads(args.saved.read_text(encoding="utf8"))
        if args.split and args.split != "all":
            cases = [r for r in report["cases"] if r["split"] == args.split]
            report = {**report, "cases": cases, "total": len(cases), "passed": sum(not r["failures"] for r in cases)}
    else:
        report = asyncio.run(run(args.split or "dev"))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f'{report["passed"]}/{report["total"]} passed')
    remaining = Counter(check for row in report["cases"] for check in row["failures"])
    if remaining:
        print("Remaining checks:", dict(remaining.most_common()))
    if args.compare:
        previous = json.loads(args.compare.read_text(encoding="utf8"))
        if args.saved:
            selected = [r for r in previous["cases"] if args.split in {None, "all"} or r["split"] == args.split]
            ids = [r["id"] for r in report["cases"]]
            if not ids or len(set(ids)) != len(ids) or sorted(ids) != sorted(r["id"] for r in selected):
                parser.error("Saved comparisons require the same distinct case IDs in both samples")
        baseline = {row["id"]: set(row["failures"]) for row in previous["cases"]}
        if previous["corpus_sha256"] != report["corpus_sha256"] or not all(r["id"] in baseline for r in report["cases"]):
            parser.error("Baseline must contain these cases and the same corpus")
        regressions = {r["id"]: sorted(set(r["failures"]) - baseline[r["id"]]) for r in report["cases"]}
        regressions = {k: v for k, v in regressions.items() if v}
        recovered = [row["id"] for row in report["cases"] if baseline[row["id"]] and not row["failures"]]
        print("Newly passing:", ", ".join(recovered) or "none")
        if args.saved:
            for split in sorted({r["split"] for r in report["cases"]}):
                cases = [r for r in report["cases"] if r["split"] == split]
                wins = sum(not r["failures"] for r in cases)
                before = sum(not baseline[r["id"]] for r in cases)
                print(f"{split}: {before}/{len(cases)} -> {wins}/{len(cases)}")
        if regressions:
            print(json.dumps(regressions))
            raise SystemExit(1)


if __name__ == "__main__":
    main()
