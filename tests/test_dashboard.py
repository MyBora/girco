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


async def review_journey(path, lead, decision=None):
    """Student/Investor journey; optionally the mock organizer decides and the journey continues."""
    db = Store(path)
    world = MockSandbox(db.db)
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0))
    run, leads, tickets, campaigns = await bootstrap(api)
    state = await Journey(api, Perception(db), run, leads[lead], tickets, campaigns, True, wait_seconds=0.01).run()
    if decision:
        world.decide_eligibility(state["eligibility_id"], decision)
        run, leads, tickets, campaigns = await bootstrap(api)
        await Journey(api, Perception(db), run, leads[lead], tickets, campaigns, True, wait_seconds=0.01).run()
    await api.close()
    db.close()


@pytest.mark.parametrize("lead", ["lead_005", "lead_002"])
async def test_review_tier_waits_for_the_organizer(tmp_path, lead):
    path = tmp_path / "run.sqlite"
    await review_journey(path, lead)
    view = snapshot(path, lead)["lead"]
    cands = {c["id"]: c for c in view["decision"]["candidates"]}
    assert view["stage"] == "eligibility_wait" and view["decision"]["selected"] == "wait"
    assert view["execution"]["eligibility"]["state"] == "requested" and view["proof"] is None
    assert cands["quote"]["rule"] == "Ticket eligibility is not approved"


async def test_approved_student_order_is_pending_not_failed(tmp_path):
    path = tmp_path / "run.sqlite"
    await review_journey(path, "lead_005", "approved")
    snap = snapshot(path, "lead_005")
    view = snap["lead"]
    assert view["execution"]["eligibility"]["state"] == "approved"
    assert view["execution"]["order"]["state"] == "pending_approval" and snap["metrics"]["pending_approvals"] == 1
    proof = view["proof"]
    assert proof["pending"] and proof["pending_reasons"] == ["organizer approval"] and not proof["verified"]
    assert not [k for k, v in proof["checks"].items() if v is False]


async def test_rejected_student_stops_without_order(tmp_path):
    path = tmp_path / "run.sqlite"
    await review_journey(path, "lead_005", "rejected")
    view = snapshot(path, "lead_005")["lead"]
    assert view["execution"]["eligibility"]["state"] == "rejected"
    assert view["proof"] is None and view["execution"]["order"] is None


@pytest.mark.parametrize("lead,decision", [("lead_014", None), ("lead_003", None), ("lead_005", "approved")])
async def test_every_agent_message_matches_an_approved_template(tmp_path, lead, decision):
    path = tmp_path / "run.sqlite"
    if decision:
        await review_journey(path, lead, decision)
    else:
        await journey(path, lead=lead)
    agent_items = [i for i in snapshot(path, lead)["lead"]["journey"] if i["kind"] == "agent"]
    assert agent_items and all(i["act"] for i in agent_items)


def test_hosted_lab_report_is_read_as_recorded():
    from dashboard.snapshot import hosted_lab_runs

    runs = {r["round"]: r for r in hosted_lab_runs()}
    lab = runs["hosted-open-lab-20261129"]
    assert (lab["passed"], lab["total"], lab["task_success_pct"]) == (2, 10, 20)
    assert {s["id"] for s in lab["scenarios"] if s["score"] == 100} == {"sc_05", "sc_06"}


def test_server_never_replays_a_snapshot_from_another_schema(tmp_path):
    import json as _json

    from dashboard.server import Dashboard
    from dashboard.snapshot import SCHEMA

    app = Dashboard(tmp_path / "missing.sqlite", None, tmp_path / "cache", tmp_path / "drills", 10)
    app.cache_dir.mkdir()
    app.cache_file(None).write_text(_json.dumps({"meta": {"schema": SCHEMA - 1}}))
    assert app.cached(None) is None
    app.cache_file(None).write_text(_json.dumps({"meta": {"schema": SCHEMA}}))
    assert app.cached(None)["meta"]["schema"] == SCHEMA


async def test_crm_rows_use_the_team_status_and_add_up(tmp_path):
    from agent.runtime.crm_view import status as team_status

    path = tmp_path / "run.sqlite"
    await journey(path)  # lead_014 buys
    await journey(path, lead="lead_012", wa_reply="Bir temsilciyle görüşmek istiyorum.")
    raw = read_agent_db(path)
    crm = Builder(raw, MockView(raw["mock_world"]), path, tmp_path).build(None)["crm"]
    rows = {r["lead_id"]: r for r in crm["rows"]}
    assert len(rows) == 24 == crm["kpis"]["customers"]
    assert rows["lead_014"]["column"] == "won" and rows["lead_014"]["order"]["state"] == "confirmed_mock"
    assert rows["lead_012"]["column"] == "handoff" and any(t["lead_id"] == "lead_012" for t in crm["tasks"])
    assert rows["lead_009"]["status"] == "Do not contact" and rows["lead_009"]["opted_out"]
    profile = raw["profiles"]["lead_009"]
    assert rows["lead_009"]["status_tr"] == team_status(profile, {}, set(), profile["initial_stage"])
    assert crm["kpis"]["won"] == 1 and crm["kpis"]["revenue_usd"] == "231.2" and crm["kpis"]["handoffs"] == 1


async def test_pending_order_is_never_called_verified(tmp_path):
    path = tmp_path / "run.sqlite"
    await review_journey(path, "lead_005", "approved")
    view = snapshot(path, "lead_005")["lead"]
    assert "verified" not in view["stage_label"].lower() and "awaiting" in view["decision"]["reason"]
