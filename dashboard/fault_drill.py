"""Run the real worker against the mock sandbox with one fault armed, in a fresh database.

Never touches the agent's working database or the official sandbox. Writes
.runtime/drills/<fault>.sqlite and a JSON summary the dashboard reads.

    .venv/bin/python -m dashboard.fault_drill --fault lost_confirm
"""

import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.config import ROOT
from agent.runtime.actor import bootstrap
from agent.runtime.store import Store
from agent.runtime.worker import Worker

LEAD = "lead_014"
DESCRIPTIONS = {
    "lost_confirm": "The first POST /orders/confirm commits the order but its response is lost (timeout).",
    "duplicate_events": "Every event page is delivered twice (at-least-once delivery).",
    "sold_out": "The Founder tier sells out just before the seat hold.",
    "failed_delivery": "The WhatsApp follow-up fails (message.failed); the customer never receives it.",
}


class DrillWorld(MockSandbox):
    """MockSandbox with one fault. Same HTTP contract fixture the team's tests use."""

    def __init__(self, connection, fault):
        super().__init__(connection)
        self.fault = fault
        self.lose_confirm = fault == "lost_confirm"
        self.duplicate_events = fault == "duplicate_events"
        self.events_served = 0

    def get(self, path, params):
        result = super().get(path, params)
        if path == "events":
            self.events_served += len(result["data"])
        return result

    def post(self, path, body, headers, method):
        if path == "ticket-holds" and self.fault == "sold_out":
            tier = next(t for t in self.seed["tiers"] if t["id"] == "pass_founder")
            tier["capacity"] = tier["confirmed"] + tier["held"]
        status, result = super().post(path, body, headers, method)
        if path == "messages" and self.fault == "failed_delivery" and body.get("channel") == "whatsapp":
            mid = result["message_id"]
            events = self.data["events"]
            for event in events:
                if event.get("message_id") == mid and event["event_type"] == "message.delivered":
                    event["event_type"] = "message.failed"
            # A message that was never delivered cannot be answered.
            self.data["events"] = [e for e in events if not (e["event_type"] == "message.received"
                                                             and e["message"].get("in_reply_to") == mid)]
            self.data["messages"][mid]["status"] = "failed"
            self.persist()
        return status, result


async def drill(fault, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{fault}.sqlite"
    for suffix in ("", "-wal", "-shm"):
        Path(str(path) + suffix).unlink(missing_ok=True)
    db = Store(path)
    world = DrillWorld(db.db, fault)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    perception = Perception(db)
    try:
        worker = Worker(api, perception, await bootstrap(api), helper=True, only_lead=LEAD)
        first = await worker.sweep()
        # A fresh worker on the same state must not rebook or re-contact.
        resumed = Worker(api, perception, await bootstrap(api), helper=True, only_lead=LEAD)
        second = await resumed.sweep()
        state = db.state(api.run, LEAD)
        d = world.data
        orders = [o for o in d["orders"].values() if o["lead_id"] == LEAD]
        confirm_keys = [k for m, p, _, k in world.calls if p == "orders/confirm"]
        contacts = [p for m, p, _, _ in world.calls if m == "POST" and (p == "messages" or p.startswith("simulations/"))]
        stored_events = db.db.execute("SELECT COUNT(*) FROM events WHERE run=?", (api.run,)).fetchone()[0]
        summary = {
            "fault": fault, "description": DESCRIPTIONS[fault], "ran_at": datetime.now(timezone.utc).isoformat(),
            "db": str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path), "run_id": api.run, "lead_id": LEAD,
            "stage": state.get("stage"), "terminal": state.get("terminal"), "order_id": state.get("order_id"),
            "orders_for_customer": len(orders),
            "order_states": [o["state"] for o in orders],
            "blocked_contact_attempts": len(d["audit"]),
            "confirm_requests": len(confirm_keys), "confirm_keys_distinct": len(set(confirm_keys)),
            "holds": [h["state"] for h in d["holds"].values()],
            "contact_writes": len(contacts),
            "events_served": world.events_served, "events_unique": len(d["events"]), "events_stored": stored_events,
            "sweeps": [first, second],
        }
        (out / f"{fault}.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
        return summary
    finally:
        await perception.close()
        await api.close()
        db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault", choices=sorted(DESCRIPTIONS), required=True)
    parser.add_argument("--out", type=Path, default=ROOT / ".runtime" / "drills")
    args = parser.parse_args()
    print(json.dumps(asyncio.run(drill(args.fault, args.out))))


if __name__ == "__main__":
    main()
