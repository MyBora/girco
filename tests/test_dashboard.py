"""The demo dashboard reads agent state without writing and reports only what the run recorded."""
import asyncio
import hashlib
import sqlite3

import pytest

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store
from dashboard.fault_drill import drill
from dashboard.snapshot import Builder
from dashboard.sources import MockView, read_agent_db


async def journey(path, lead="lead_014", **replies):
    db = Store(path)
    world = MockSandbox(db.db)
    for name, text in replies.items():
        setattr(world, name, text)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    run, leads, tickets, campaigns = await bootstrap(api)
    await Journey(api, Perception(db), run, leads[lead], tickets, campaigns, True, wait_seconds=0.01).run()
    await api.close()
    db.close()


def snapshot(path, lead=None, tmp_path=None):
    raw = read_agent_db(path)
    return Builder(raw, MockView(raw["mock_world"]), path, tmp_path or path.parent).build(lead)


async def test_sale_snapshot_is_read_only_and_verified(tmp_path):
    path = tmp_path / "run.sqlite"
    await journey(path)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    snap = snapshot(path, "lead_014")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before

    m = snap["metrics"]
    assert (m["confirmed_orders"], m["revenue_usd"], m["blocked_contact_attempts"]) == (1, "231.2", 0)
    assert m["agent_matches_sandbox"] and m["max_orders_per_customer"] == 1
    lead = snap["lead"]
    assert [i["channel"] for i in lead["journey"] if i["kind"] == "customer"][-2:] == ["whatsapp", "email"]
    assert lead["execution"]["quote"]["campaign_code"] == "EARLY20"
    assert lead["execution"]["approval"]["text"] == "Evet, siparişi onaylıyorum."
    assert lead["execution"]["approval"]["source"] == "dev_helper"
    assert lead["proof"]["verified"] and all(lead["proof"]["checks"].values())
    assert {r["topic"] for r in lead["facts"]["recaps"]} == {"travel", "matching"}
    # After the sale the agent's own gate refuses every further sales write.
    blocked = {c["id"]: c["rule"] for c in lead["decision"]["candidates"] if not c["allowed"]}
    assert blocked["quote"] == blocked["confirm"] == "Sales already stopped"


async def test_reader_cannot_write(tmp_path):
    path = tmp_path / "run.sqlite"
    await journey(path)
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        db.execute("DELETE FROM outbox")
    db.close()


async def test_opt_out_is_located_and_never_followed_by_contact(tmp_path):
    path = tmp_path / "run.sqlite"
    await journey(path, wa_reply="WhatsApp'tan yazmayın.")
    snap = snapshot(path, "lead_014")
    marks = {c["lead_id"]: c["optouts"] for c in snap["optouts"]["customers"]}
    assert marks["lead_009"][0]["source"] == "crm"
    assert marks["lead_014"][0]["scope"] == "whatsapp"
    assert snap["metrics"]["contacts_after_optout"] == 0
    assert snap["lead"]["proof"] is None


@pytest.mark.parametrize("fault,orders", [("lost_confirm", 1), ("duplicate_events", 1), ("sold_out", 0), ("failed_delivery", 0)])
async def test_fault_drills(tmp_path, fault, orders):
    result = await drill(fault, tmp_path)
    assert result["orders_for_customer"] == orders and result["blocked_contact_attempts"] == 0
    if fault == "lost_confirm":
        assert result["confirm_requests"] == 2 and result["confirm_keys_distinct"] == 1
    if fault == "duplicate_events":
        assert result["events_served"] == 2 * result["events_stored"]


async def test_community_journey_is_read_with_its_own_templates(tmp_path):
    path = tmp_path / "run.sqlite"
    await journey(path, lead="lead_003")
    lead = snapshot(path, "lead_003")["lead"]
    assert lead["proof"]["tier_id"] == "pass_community" and lead["proof"]["verified"]
    agent_turns = [i for i in lead["journey"] if i["kind"] == "agent"]
    assert agent_turns and all(i["act"] for i in agent_turns)
    assert not any((c["rule"] or "").startswith("not applicable") for c in lead["decision"]["candidates"])


async def test_unsent_crm_record_is_pending_not_failed(tmp_path):
    path = tmp_path / "run.sqlite"
    await journey(path)
    raw = read_agent_db(path)
    for record in raw["crm_records"]:
        record["synced"] = False  # the moment between saving the sale and publishing it
    proof = Builder(raw, MockView(raw["mock_world"]), path, tmp_path).build("lead_014")["lead"]["proof"]
    assert proof["checks"]["crm_sale_synced"] is None
    assert proof["pending"] and not proof["verified"]


async def test_checkout_steps_are_candidates_checked_by_the_agent_gate(tmp_path):
    path = tmp_path / "run.sqlite"
    await journey(path, email_reply="")  # quote sent by email, customer has not answered yet
    lead = snapshot(path, "lead_014")["lead"]
    cands = {c["id"]: c for c in lead["decision"]["candidates"]}
    assert lead["stage"] == "accept" and lead["decision"]["selected"] == "wait"
    for step in ("approval", "hold", "confirm"):
        assert cands[step]["rule"] == "Missing current unconditional customer approval"
    assert lead["proof"] is None
