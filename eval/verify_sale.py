"""Recheck one completed open dev sale from its saved checkpoint, using GET requests only."""
import argparse
import asyncio
import json
from pathlib import Path
import sqlite3

from agent.adapters.sandbox import Sandbox
from agent.config import ROOT, Settings
from agent.core.acceptance import explicit_yes
from agent.core.channels import closing_prompt
from agent.core.compliance import OPEN_SCENARIOS, require
from agent.core.models import OrderReceipt, Quote, matching_order
from agent.runtime.actor import pages
from agent.runtime.event_loop import current_customer_answer, customer_inbound
from agent.runtime.store import Store


def verified_receipt(run, lead, state, history, rows):
    quote = Quote.model_validate(state["quote"])
    require(state.get("stage") == "done" and len(rows) == 1, "Expected exactly one completed sale")
    recovered = matching_order(rows, lead, quote.quote_id, state["hold_id"])
    require(recovered is not None, "Unable to recover a unique matching receipt")
    order = OrderReceipt.model_validate(recovered)
    require(order.order_id == state["order_id"] and order.lead_id == quote.lead_id == lead
            and order.quote_id == quote.quote_id == state["asked_quote"] and order.hold_id == state["hold_id"]
            and (order.tier_id, order.quantity, order.amount_usd) == (quote.tier_id, quote.quantity, quote.final_price_usd)
            and order.state == state["order_state"], "Order does not match the recorded sale")
    prompt = closing_prompt(state)
    aid, evidence = state["approval_id"], state["evidence"]
    approvals = [e for e in history if e["event_type"] == "customer.approval_recorded" and
                 (e.get("payload") or e).get("approval_id") == aid and (e.get("payload") or e).get("quote_id") == order.quote_id]
    approval = None
    for candidate in approvals:
        details = candidate.get("payload") or candidate
        if type(candidate.get("sequence")) is not int or details.get("message_id", evidence) != evidence:
            continue
        before = [e for e in history if type(e.get("sequence")) is int and e["sequence"] <= candidate["sequence"]]
        if current_customer_answer(before, evidence, prompt) and any(m.get("message_id") == evidence and
                explicit_yes(m["text"], quantity=quote.quantity) for e in before if (m := customer_inbound(e))):
            approval = details
            break
    require(approval is not None, "Missing recorded approval linked to the customer confirmation")
    return {"run_id": run, "lead_id": lead, "channel": prompt["channel"], "offer_message_id": prompt["message_id"],
            "customer_message_id": evidence, "approval_id": aid, "approval_source": approval.get("source"),
            **order.model_dump(mode="json", exclude={"lead_id"}), "campaign_code": quote.campaign_code,
            "orders_for_lead": len(rows)}


async def verify(path, scenario, lead):
    db = Store(":memory:")
    api = Sandbox(Settings.load().sandbox_key.get_secret_value(), db, expected_kind="dev")
    try:
        # Never migrate or write to the worker's database during an independent audit.
        source = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
        try:
            source.backup(db.db)
        finally:
            source.close()
        run = api.verify_run(await api.read("runs/current"))
        api.run = run
        allowed = await pages(api, "scenarios")
        require(any(s.get("visibility") == "open" and s.get("id") == scenario and s.get("lead_id") == lead
                    for s in allowed), "Not a matching open dev scenario")
        state = db.state(run, lead)
        rows = await pages(api, "orders", lead_id=lead)
        api.verify_run(await api.read("runs/current"))
        return verified_receipt(run, lead, state, db.history(run, lead), rows)
    finally:
        await api.close()
        db.close()


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--open-scenario", required=True, choices=OPEN_SCENARIOS)
    p.add_argument("--lead", required=True)
    p.add_argument("--db", type=Path, default=ROOT / ".runtime" / "dev.sqlite")
    p.add_argument("--output", type=Path)
    args = p.parse_args()
    result = json.dumps(asyncio.run(verify(args.db, args.open_scenario, args.lead)), indent=2)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf8")
    print(result)
