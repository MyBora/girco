import pytest

from agent.adapters.mock_sandbox import Fault
from agent.core.compliance import Blocked
from test_m2 import elif_actor, setup


async def test_no_quote_or_checkout_when_stock_is_already_gone():
    async with setup() as (world, worker):
        tier = next(t for t in world.seed["tiers"] if t["id"] == "pass_founder")
        tier["capacity"] = tier["confirmed"] + tier["held"]
        journey = elif_actor(worker)
        state = await journey.run()
        assert state["terminal"] == "sold out"
        assert not any(world.data[k] for k in ("quotes", "holds", "orders", "messages"))
        assert "tükendi" in world.data["leads"][journey.lead_id]["notes"]


async def test_opted_out_response_remembers_the_contact_channel(monkeypatch):
    async with setup() as (world, worker):
        post = world.post

        def revoked(path, body, headers, method):
            if path == "messages":
                raise Fault(403, "OPTED_OUT")
            return post(path, body, headers, method)

        monkeypatch.setattr(world, "post", revoked)
        worker.only_lead = "lead_014"
        await worker.sweep()
        assert worker.api.store.suppressed(worker.api.run, worker.only_lead) == {"whatsapp"}


async def test_dev_lab_accepts_every_open_scenario_and_the_all_scenarios_request(monkeypatch):
    async with setup() as (world, worker):
        bodies = []

        def evaluate(path, body, headers, method):
            assert path == "dev/evaluate"
            bodies.append(dict(body))
            return 200, {"reports": []}

        monkeypatch.setattr(world, "post", evaluate)
        scenarios = ["sc_01", "sc_02", "sc_03", "sc_04", "sc_05", "sc_06", "sc_07", "sc_08", "sc_13", "sc_14"]
        for scenario in [*scenarios, None, None]:
            await worker.api.evaluate(scenario, "offline", "test-round")
        assert [b.get("scenario_id") for b in bodies] == [*scenarios, None]
        assert bodies[-1] == {"agent_version": "offline"}
        with pytest.raises(Blocked):
            await worker.api.evaluate("sc_09", "offline", "test-round")
