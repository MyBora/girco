"""Run one customer journey with the team's agent on the mock sandbox, slowly enough to watch live.

Same code path as `agent.runtime.main --m1` (Journey + MockSandbox + Sandbox adapter); the only
difference is a pause before every write so the dashboard shows each step as it happens.

    .venv/bin/python -m dashboard.demo_run --lead lead_014 --pace 2
    .venv/bin/python -m dashboard.demo_run --lead lead_015 --wa-reply "WhatsApp'tan yazmayın."
    .venv/bin/python -m dashboard.demo_run --lead lead_005 --organizer-decides approved   # Student Pass
"""

import argparse
import asyncio
import json
from pathlib import Path

import httpx
from filelock import FileLock, Timeout

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.config import ROOT
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store


async def run(args, db):
    world = MockSandbox(db.db)
    if args.wa_reply is not None:
        world.wa_reply = args.wa_reply
    if args.email_reply is not None:
        world.email_reply = args.email_reply

    async def paced(request):
        if request.method != "GET":
            await asyncio.sleep(args.pace)
        return world.handle(request)

    api = Sandbox("mock", db, transport=httpx.MockTransport(paced))
    perception = Perception(db)
    try:
        run_info, leads, tickets, campaigns = await bootstrap(api)
        state = await Journey(api, perception, run_info, leads[args.lead], tickets, campaigns, helper=True).run()
        if args.organizer_decides and state.get("stage") == "eligibility_wait":
            # The organizer's review, as the mock models it (same helper the team's tests use).
            await asyncio.sleep(args.pace)
            world.decide_eligibility(state["eligibility_id"], args.organizer_decides)
            run_info, leads, tickets, campaigns = await bootstrap(api)
            state = await Journey(api, perception, run_info, leads[args.lead], tickets, campaigns, helper=True).run()
        return {"run_id": api.run, "lead": args.lead, "stage": state["stage"], "reason": state.get("terminal"),
                "order_id": state.get("order_id")}
    finally:
        await perception.close()
        await api.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lead", default="lead_014")
    parser.add_argument("--pace", type=float, default=2.0, help="seconds to wait before each write")
    parser.add_argument("--db", type=Path, default=ROOT / ".runtime" / "mock.sqlite")
    parser.add_argument("--wa-reply", help="synthetic customer's WhatsApp reply (mock fixture)")
    parser.add_argument("--email-reply", help="synthetic customer's email reply (mock fixture)")
    parser.add_argument("--organizer-decides", choices=("approved", "rejected"),
                        help="Student/Investor: the mock organizer decides the eligibility request, then the journey continues")
    args = parser.parse_args()
    args.db.parent.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(args.db) + ".lock", timeout=0):
            db = Store(args.db)
            try:
                print(json.dumps(asyncio.run(run(args, db)), indent=2))
            finally:
                db.close()
    except Timeout:
        parser.exit(1, "Another agent is using this state database.\n")


if __name__ == "__main__":
    main()
