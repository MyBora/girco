import asyncio
from collections import Counter
from contextlib import asynccontextmanager
from copy import deepcopy
import json
from datetime import timedelta

import pytest

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox, SandboxError
from agent.core.acceptance import opt_out
from agent.core.compliance import Blocked
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.event_loop import KNOWN, collect
from agent.runtime.store import Store
from agent.runtime.worker import Worker


@asynccontextmanager
async def setup(path=":memory:", *, kind="dev", expected_kind="dev"):
    db = Store(path)
    world = MockSandbox(db.db)
    world.data["kind"] = kind
    api = Sandbox("mock", db, transport=world.transport, sleep=lambda _: asyncio.sleep(0), expected_kind=expected_kind)
    model = Perception(db)
    try:
        snapshot = await bootstrap(api)
        yield world, Worker(api, model, snapshot, helper=True)
    finally:
        await model.close()
        await api.close()
        db.close()


def only_elif(worker):
    worker.only_lead = "lead_014"


def elif_actor(worker):
    return Journey(worker.api, worker.model, worker.run, worker.leads["lead_014"],
                   worker.tickets, worker.campaigns, True, wait_seconds=0)


async def test_hidden_worker_waits_for_matching_server_approval_and_recovers_one_order():
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        only_elif(worker)
        lead = worker.only_lead
        assert (await worker.sweep())["stages"] == {"approval": 1}
        quote = worker.api.store.state(worker.api.run, lead)["asked_quote"]
        world.event("fixture.unrecognized", lead, quote_id=quote, approval_id="unknown")
        world.event("customer.approval_recorded", lead, quote_id=quote, approval_id="wrong_message", message_id="unrelated")
        world.event("customer.approval_recorded", lead, quote_id="different_quote", approval_id="wrong")
        world.event("customer.approval_recorded", "other_lead", quote_id=quote, approval_id="wrong_lead")
        world.event("customer.approval_recorded", lead, payload={"quote_id": quote, "lead_id": "other_lead",
                                                      "approval_id": "conflicting_lead"})
        world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
        assert (await worker.sweep())["stages"] == {"approval": 1}
        assert not world.data["holds"] and not world.data["orders"]

        world.data["approvals"]["recorded"] = {"lead_id": lead, "quote_id": quote}
        world.event("customer.approval_recorded", lead, payload={"quote_id": quote, "approval_id": "recorded"})
        world.data["now"] = (world.now + timedelta(minutes=2)).isoformat()
        world.lose_confirm = True
        assert (await worker.sweep())["stages"] == {"done": 1}
        restarted = Worker(worker.api, worker.model, await bootstrap(worker.api), helper=True, only_lead=lead)
        await restarted.sweep()
        order, = world.data["orders"].values()
        assert order["lead_id"] == lead and order["quote_id"] == quote and order["state"] == "confirmed_mock"
        assert len(world.data["holds"]) == 1
        assert not any(route.startswith("dev/") for _, route, _, _ in world.calls)


async def test_run_kind_must_match_at_start_and_during_worker():
    with pytest.raises(Blocked, match="Active run changed"):
        async with setup(kind="hidden"):
            pytest.fail("The default worker accepted a hidden run")
    async with setup(kind="hidden", expected_kind="hidden") as (world, worker):
        world.calls.clear()
        world.data["kind"] = "dev"
        with pytest.raises(Blocked, match="Invalid dev evaluation"):
            await worker.api.evaluate("sc_07", "test", "wrong_kind")
        with pytest.raises(Blocked, match="Active run changed"):
            await worker.sweep()
        assert [route for _, route, _, _ in world.calls] == ["runs/current"]


async def test_pool_sc05_and_sc07_with_lost_confirm_and_restart(tmp_path):
    path = tmp_path / "m2.db"
    async with setup(path) as (w, worker):
        # The seed marks Onur booked but ships no order rows. Represent his
        # pre-existing sale explicitly to check that its count remains one.
        existing = dict(order_id="order_existing", lead_id="lead_010", tier_id="pass_founder", quantity=1,
                        quote_id="quote_existing", hold_id="hold_existing", state="confirmed_mock",
                        payment_status="not_charged", amount_usd=289)
        w.data["orders"]["order_existing"] = existing.copy()
        w.calls.clear()
        w.lose_confirm = True
        assert await worker.sweep() == {"dispatched": 21, "stages": {"done": 11, "eligibility_wait": 8, "intro_wait": 2}}
        assert {r["lead_id"] for r in w.data["eligibility-requests"].values()} == {
            "lead_002", "lead_005", "lead_007", "lead_013", "lead_017", "lead_018", "lead_023", "lead_024"}
        counts = Counter(o["lead_id"] for o in w.data["orders"].values())
        assert counts["lead_010"] == 1 and w.data["orders"]["order_existing"] == existing
        assert len(counts) == 12 and set(counts.values()) == {1}
        new_tiers = Counter(o["tier_id"] for oid, o in w.data["orders"].items() if oid != "order_existing")
        assert new_tiers == {"pass_founder": 7, "pass_community": 4}
        assert len({k for _, path, _, k in w.calls if path == "orders/confirm"}) == 11
        assert sum(path == "orders/confirm" for _, path, _, _ in w.calls) == 12
        for _, route, body, _ in w.calls:
            assert body.get("lead_id") not in {"lead_009", "lead_010", "lead_021"}
            assert route not in {"leads/lead_009", "leads/lead_010", "leads/lead_021"}
        assert not w.data["audit"]
    async with setup(path) as (w, worker):
        w.calls.clear()
        assert (await worker.sweep())["stages"] == {"eligibility_wait": 8, "intro_wait": 2}
        assert not [r for r in w.calls if r[0] != "GET"] and not w.data["audit"]


async def test_two_stale_actors_share_one_session_and_order():
    async with setup() as (w, worker):
        w.lose_confirm = True
        a, b = elif_actor(worker), elif_actor(worker)
        first, second = await asyncio.gather(a.run(), b.run())
        assert first["order_id"] == second["order_id"]
        assert len(w.data["sessions"]) == len(w.data["orders"]) == 1
        assert Counter(a["type"] for a in w.data["activities"]) == {"call_summary": 1, "touchpoint": 3}
        assert len(w.data["messages"]) == 2 and not w.data["audit"]


async def test_optout_then_crash_before_session_close_resumes_without_contact(tmp_path, monkeypatch):
    path = tmp_path / "voice-stop.db"
    async with setup(path) as (w, worker):
        j = elif_actor(worker)
        post = w.post
        def stop_on_answer(route, body, headers, method):
            status, response = post(route, body, headers, method)
            if route == "simulations/start":
                response["next"]["text"] = "Please do not contact me again."
            return status, response
        monkeypatch.setattr(w, "post", stop_on_answer)
        write = j.write
        async def crash_before_end(action, body, intent):
            if action == "end":
                raise RuntimeError("power loss")
            return await write(action, body, intent)
        monkeypatch.setattr(j, "write", crash_before_end)
        with pytest.raises(RuntimeError, match="power loss"):
            await j.run()
        assert j.s["stage"] == "end_voice" and j.s["dnc"] == ["all"]
    async with setup(path) as (w, worker):
        only_elif(worker)
        assert (await worker.sweep())["stages"] == {"stopped": 1}
        writes = [route for method, route, _, _ in w.calls if method != "GET"]
        assert len(writes) == 1 and writes[0].endswith("/end")
        assert not any(s["active"] for s in w.data["sessions"].values())
        assert not w.data["messages"] and not w.data["orders"] and not w.data["audit"]


async def test_informal_voice_optout_ends_session_before_next_turn(monkeypatch):
    async with setup() as (world, worker):
        post = world.post

        def withdraw(path, body, headers, method):
            status, result = post(path, body, headers, method)
            if path == "simulations/start":
                result["next"]["text"] = "Beni artık arama."
            return status, result

        monkeypatch.setattr(world, "post", withdraw)
        actor = elif_actor(worker)
        await actor.run()
        assert not any(path.endswith("/turns") for _, path, _, _ in world.calls)
        assert worker.api.store.suppressed(worker.api.run, actor.lead_id) == {"voice"}
        assert not any(s["active"] for s in world.data["sessions"].values())
        assert not world.data["messages"] and not world.data["orders"]


async def test_late_inbound_wakes_waiter_after_restart(tmp_path):
    path = tmp_path / "waiter.db"
    async with setup(path) as (w, worker):
        only_elif(worker)
        w.email_reply = ""
        assert (await worker.sweep())["stages"] == {"accept": 1}
        await worker.sweep()  # consume the earlier WhatsApp signal
        assert (await worker.sweep())["dispatched"] == 0
        w.calls.clear()
        for _ in range(6):
            w.data["now"] = (w.now + timedelta(minutes=1)).isoformat()
            assert (await worker.sweep())["dispatched"] == 0
        assert not any(route.startswith("leads/") or method != "GET" for method, route, _, _ in w.calls)
        email = next(m for m in w.data["messages"].values() if m["channel"] == "email")
        w.event("message.received", "lead_014", channel="email", thread_id=email["thread_id"],
                message=dict(message_id="late_reply", text="I confirm this order", direction="inbound", sender="synthetic_customer_ai",
                             in_reply_to=email["message_id"]))
        w.persist()
    async with setup(path) as (w, worker):
        only_elif(worker)
        assert (await worker.sweep())["stages"] == {"done": 1}
        assert len(w.data["messages"]) == 2 and len(w.data["orders"]) == 1


async def test_late_duplicate_cross_channel_optout_is_durable(tmp_path):
    path = tmp_path / "stop.db"
    async with setup(path) as (w, worker):
        only_elif(worker)
        w.event("message.received", "lead_014", channel="email",
                message={"text": "Don't message me on WhatsApp.", "message_id": "inbound_stop"})
        w.data["events"][0]["sequence"] = 1
        later = w.event("lead.updated", "lead_014")
        w.data["events"].reverse()
        await asyncio.gather(collect(worker.api), collect(worker.api))
        db, run = worker.api.store, worker.api.run
        assert db.suppressed(run, "lead_014") == {"whatsapp"}
        assert len(db.history(run, "lead_014")) == 2
        with pytest.raises(ValueError, match="another run"):
            db.ingest(run, [{**later, "run_id": "other"}], "wrong", KNOWN)
        assert db.cursor(run) != "wrong"
        w.persist()
    async with setup(path) as (w, worker):
        only_elif(worker)
        await worker.sweep()
        assert not any(body.get("lead_id") == "lead_014" for _, _, body, _ in w.calls)
        assert not w.data["audit"]


async def test_optout_ingested_while_writer_waits_for_a_slot(monkeypatch):
    async with setup() as (w, worker):
        a = elif_actor(worker)
        api = worker.api
        refreshed = asyncio.Event()
        async def cached_refresh():
            refreshed.set()
        monkeypatch.setattr(a, "refresh", cached_refresh)
        api.limiter.limit = 1
        async with api.limiter.slot():
            task = asyncio.create_task(a.write("start", {"lead_id": "lead_014", "mode": "ai_to_ai_voice"}, "session-1"))
            await refreshed.wait()
            event = w.event("message.received", "lead_014", channel="email", message={"text": "Do not contact me"})
            api.store.ingest(api.run, [event], "after-stop", KNOWN)
        with pytest.raises(Blocked, match="suppressed"):
            await task
        assert not w.data["sessions"] and not w.data["audit"]


async def test_watch_recovers_transient_poll_failure_and_stops_on_run_change(monkeypatch):
    async with setup() as (_, worker):
        sleeps = []
        errors = iter([SandboxError(503, "TEMPORARILY_OVERLOADED"), None, Blocked("Active run changed")])
        async def sweep():
            err = next(errors)
            if err:
                raise err
        async def sleep(delay):
            sleeps.append(delay)
        monkeypatch.setattr(worker, "sweep", sweep)
        monkeypatch.setattr(worker.api, "sleep", sleep)
        with pytest.raises(Blocked, match="Active run changed"):
            await worker.watch()
        assert sleeps == [1, 1]


async def test_paged_thousand_lead_intake_excludes_optouts_and_stale_booked_crm():
    async with setup() as (w, worker):
        template = w.data["leads"]["lead_014"]
        leads = {}
        for i in range(1000):
            lead = deepcopy(template)
            lead["id"] = f"load_{i}"
            lead["permissions"]["opted_out_all"] = i > 1
            leads[lead["id"]] = lead
        w.data["leads"] = leads
        w.data["orders"]["existing"] = dict(order_id="existing", lead_id="load_1", tier_id="pass_founder",
                                            quantity=1, quote_id="old_quote", hold_id="old_hold", state="confirmed_mock")
        snapshot = await bootstrap(worker.api)
        assert len(snapshot[1]) == 1000
        worker = Worker(worker.api, worker.model, snapshot, helper=True)
        w.calls.clear()
        assert await worker.sweep() == {"dispatched": 1, "stages": {"done": 1}}
        new_sessions = [body["lead_id"] for _, route, body, _ in w.calls if route == "simulations/start"]
        assert new_sessions == ["load_0"]
        assert len(w.data["orders"]) == 2 and not w.data["audit"]


@pytest.mark.parametrize("version", [0, 2])
def test_old_database_backfills_optouts_atomically(tmp_path, version):
    path = tmp_path / "old.db"
    db = Store(path)
    event = {"event_id": "old", "lead_id": "lead", "event_type": "message.received", "channel": "email",
             "message": {"text": "Beni artık arama."}}
    with db.db:
        db.db.execute("INSERT INTO events VALUES(?,?,?,?,?)", ("run", "old", "lead", "message.received", json.dumps(event)))
        db.db.execute("INSERT INTO leads_local VALUES(?,?,?)", ("run", "lead", json.dumps({"dnc": ["email"]})))
        db.db.execute(f"PRAGMA user_version={version}")
    db.close()
    db = Store(path)
    assert db.suppressed("run", "lead") == {"voice", "email"}
    assert not db.suppressed("other", "lead")
    db.close()


async def test_dev_evaluation_does_not_touch_a_lead_and_refuses_hidden(monkeypatch):
    async with setup() as (w, worker):
        api = worker.api
        def post(path, body, headers, method):
            assert path == "dev/evaluate" and body["scenario_id"] == "sc_07"
            return 200, {"fixture_score": 1}
        monkeypatch.setattr(w, "post", post)
        w.calls.clear()
        for _ in range(2):
            assert (await api.evaluate("sc_07", "test", "round1"))["fixture_score"] == 1
        assert [r[1] for r in w.calls] == ["runs/current", "dev/evaluate"]
        w.data["kind"] = "hidden"
        with pytest.raises(Blocked):
            await api.evaluate("sc_05", "test", "round2")
        assert w.calls[-1][1] == "runs/current"


@pytest.mark.parametrize(("utterance", "scope"), [
    ("WhatsApp'tan yazmayın", "whatsapp"), ("Stop calling me", "voice"),
    ("Don't email or call me, please.", "all"), ("Stop emailing me", "email"),
    ("Please stop", "all"), ("Bana ulaşmayın", "all"), ("Send me an email", None),
    ("Please do not send me any more emails.", "email"), ("Stop sending me emails.", "email"),
    ("Is there a bus stop near the venue?", None), ("Arama motorunda buldum.", None),
    ("We're at the bus stop. Stop contacting me.", "all"),
])
def test_opt_out_scope_across_channels(utterance, scope):
    assert opt_out(utterance, "email") == scope
