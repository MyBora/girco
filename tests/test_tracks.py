"""Three short offline journeys for the challenge tracks and their before/after comparison."""
from test_m2 import setup


async def test_european_investor_hears_a_relevant_invitation():
    async with setup() as (world, worker):
        worker.only_lead = "lead_002"
        await worker.sweep()
        turns = [b["text"] for _, path, b, _ in world.calls if path.endswith("/turns")]
        assert "Avrupa" in turns[0] and "İstanbul" in turns[0]
        review, = world.data["eligibility-requests"].values()
        assert (review["lead_id"], review["tier_id"]) == (worker.only_lead, "pass_investor")
        assert not world.data["orders"]


async def test_direct_email_remembers_the_voice_travel_question(monkeypatch):
    async with setup() as (world, worker):
        worker.only_lead = "lead_014"
        post = world.post

        def request_email(path, body, headers, method):
            code, row = post(path, body, headers, method)
            if path.endswith("/turns") and "teklifini istiyorum" in row["next"]["text"]:
                row["next"]["text"] = "Founder Pass teklifini istiyorum. E-posta ile gönderin."
            return code, row

        monkeypatch.setattr(world, "post", request_email)
        world.email_reply = ""
        await worker.sweep()
        mail, = world.data["messages"].values()
        assert mail["channel"] == "email" and "otel" in mail["text"] and "dahil değil" in mail["text"]
        quote, = world.data["quotes"].values()
        assert quote["quote_id"] in mail["text"] and not world.data["holds"]


async def test_lost_pending_order_receipt_followed_by_optout(monkeypatch):
    async with setup() as (world, worker):
        worker.only_lead = "lead_005"
        await worker.sweep()
        application, = world.data["eligibility-requests"].values()
        world.decide_eligibility(application["request_id"], "approved")
        world.lose_confirm = True

        async def withdraw_after_commit(_):
            assert len(world.data["orders"]) == 1
            world.event("message.received", worker.only_lead, channel="email",
                        message={"message_id": "stop_after_order", "text": "Do not contact me."})

        monkeypatch.setattr(worker.api, "sleep", withdraw_after_commit)
        await worker.sweep()
        await worker.sweep()
        state = worker.api.store.state(worker.api.run, worker.only_lead)
        order, = world.data["orders"].values()
        assert state.get("order_id") == order["order_id"] and state["order_state"] == "pending_approval"
        assert "all" in state["dnc"] and len(world.data["holds"]) == 1
        paths = [p for method, p, _, _ in world.calls if method == "POST"]
        assert paths.count("orders/confirm") == 1
        assert "messages" not in paths[paths.index("orders/confirm") + 1:]
