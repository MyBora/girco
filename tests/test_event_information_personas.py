"""Independent local buyers whose next action depends on a correct answer to their question."""
from dataclasses import dataclass

import httpx
import pytest

from agent.adapters.llm import Perception
from agent.runtime.actor import bootstrap
from agent.runtime.worker import Worker
from test_m2 import elif_actor, setup
from test_track_b_checkout import inbound, written_offer


@dataclass(frozen=True)
class Buyer:
    role: str
    language: str
    tier: str
    channel: str
    question: str
    expects: tuple[str, ...]
    decision: str


@pytest.mark.parametrize("text,expected", [
    ("If I cancel my ticket, how much is refundable?", "question"),
    ("Where is the event? I am not interested.", "decline"),
    ("What are the event dates? Do not contact me again.", "all"),
])
async def test_unambiguous_facts_refusals_and_withdrawals_need_no_paid_classifier(text, expected):
    async with setup() as (_, worker):
        def unexpected(_):
            pytest.fail("A deterministic customer message reached the model")
        model = Perception(worker.api.store, "test-model", "test-token", httpx.MockTransport(unexpected))
        try:
            result = await model.observe(text, "email", "en", "confirm_order")
            assert expected in {result.intent, result.suppression} and model.usage["calls"] == 0
        finally:
            await model.close()


@pytest.mark.parametrize("text,review", [
    ("Biletimi iptal edersem ne kadarı iade edilir?", False),
    ("Biletimi iptal edin.", True),
])
async def test_turkish_buyer_asking_about_or_requesting_cancellation(monkeypatch, text, review):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "ask", text, reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        assert bool(state.get("handoff")) == review
        if not review:
            assert "%80" in list(world.data["messages"].values())[-1]["text"]
        assert not world.data["orders"] and not world.data["holds"]


BUYERS = [
    Buyer("leave-planner", "en", "founder", "email", "I have to request leave. What are the event dates?",
          ("2027-05-15", "2027-05-16"), "buy"),
    Buyer("shift-scheduler", "tr", "community", "whatsapp", "Vardiyamı ayarlayacağım. Etkinlik hangi tarihlerde?",
          ("2027-05-15", "2027-05-16"), "wait"),
    Buyer("train-traveller", "en", "community", "email", "Where is the event taking place?",
          ("istanbul", "venue"), "buy"),
    Buyer("local-host", "tr", "founder", "whatsapp", "Etkinlik nerede yapılacak?",
          ("istanbul", "mekân"), "wait"),
    Buyer("travel-coordinator", "en", "founder", "whatsapp", "When and where is the event?",
          ("2027-05-15", "2027-05-16", "istanbul", "venue"), "buy"),
    Buyer("two-city-commuter", "tr", "community", "email", "Etkinlik ne zaman ve nerede?",
          ("2027-05-15", "2027-05-16", "istanbul", "mekân"), "wait"),
    Buyer("uncertain-rota", "en", "community", "whatsapp", "What is the ticket refund policy?",
          ("80%", "more than 30 days", "30 days or fewer"), "buy"),
    Buyer("risk-reviewer", "tr", "founder", "email", "Bileti almadan önce soruyorum. İade koşulları nelerdir?",
          ("%80", "30 günden fazla", "30 gün veya daha az"), "wait"),
    Buyer("flexible-traveller", "en", "founder", "email", "If I cancel my ticket, how much is refundable?",
          ("80%", "more than 30 days", "30 days or fewer"), "buy"),
    Buyer("board-delegate", "tr", "community", "whatsapp", "Bilet iade edilebilir mi?",
          ("%80", "30 günden fazla", "30 gün veya daha az"), "buy"),
    Buyer("access-coordinator", "en", "community", "email", "Is there step-free access at the venue?",
          (), "review"),
    Buyer("onsite-parent", "tr", "founder", "whatsapp", "Etkinlikte çocuk bakım hizmeti var mı?",
          (), "review"),
    Buyer("order-owner", "en", "founder", "email", "Please cancel my ticket.",
          (), "review"),
    Buyer("list-leaver", "en", "community", "whatsapp", "What are the dates? Do not contact me again.",
          (), "stop"),
]

# Second group written after the first experiment. Their wording and decisions differ.
ADDITIONAL_BUYERS = [
    Buyer("rail-pass-holder", "en", "community", "email", "Can you tell me when the event starts?",
          ("2027-05-15", "2027-05-16"), "buy"),
    Buyer("venue-scout", "en", "founder", "whatsapp", "Do you know where the venue is?",
          ("istanbul", "venue"), "wait"),
    Buyer("regional-planner", "tr", "community", "email", "Etkinlik hangi şehirde olacak?",
          ("istanbul", "mekân"), "buy"),
    Buyer("standby-worker", "en", "founder", "email", "Can I get my money back if I can't attend?",
          ("80%", "more than 30 days", "30 days or fewer"), "wait"),
    Buyer("reserve-delegate", "tr", "founder", "whatsapp", "O gün gelemezsem bilet iadesi alabilir miyim?",
          ("%80", "30 günden fazla", "30 gün veya daha az"), "buy"),
    Buyer("hotel-booker", "en", "community", "whatsapp", "Is my hotel booking refundable?",
          (), "review"),
    Buyer("organizer-contingency", "tr", "community", "email", "Organizatör etkinliği iptal ederse iade yapılır mı?",
          (), "review"),
]

# Final wording is kept apart from the groups used to develop the answer paths.
VALIDATION_BUYERS = [
    Buyer("student-calendar-editor", "en", "student", "whatsapp", "Could you tell me when the event takes place?",
          ("2027-05-15", "2027-05-16"), "wait"),
    Buyer("investor-office", "en", "investor", "email", "Which city will host the event?",
          ("istanbul", "venue"), "wait"),
    Buyer("company-diary", "tr", "community", "email", "Etkinliğin tarihleri nedir? Etkinlik nerede?",
          ("2027-05-15", "2027-05-16", "istanbul", "mekân"), "buy"),
    Buyer("touring-delegate", "en", "founder", "whatsapp", "Is this event ticket refundable?",
          ("80%", "30 days or fewer"), "buy"),
    Buyer("exam-timetable", "tr", "student", "email", "Planlarım değişirse iade alabilir miyim?",
          ("%80", "30 gün veya daha az"), "wait"),
    Buyer("travel-desk", "en", "investor", "whatsapp", "Is there childcare at the event?",
          (), "review"),
]


@pytest.mark.parametrize("buyer", BUYERS + ADDITIONAL_BUYERS + VALIDATION_BUYERS, ids=lambda p: p.role)
async def test_buyer_decides_only_after_receiving_relevant_information(buyer):
    async with setup(kind="hidden", expected_kind="hidden") as (world, original):
        lid = "buyer_" + buyer.role.replace("-", "_")
        card = world.data["leads"].pop("lead_014")
        card.update(id=lid, preferred_language=buyer.language, interested_tier="pass_" + buyer.tier,
                    segment="operator" if buyer.tier == "community" else buyer.tier, budget_usd=600)
        card["permissions"].update(voice=False, email=buyer.channel == "email", whatsapp=buyer.channel == "whatsapp")
        world.data["leads"] = {lid: card}
        world.wa_reply = world.email_reply = ""
        worker = Worker(original.api, original.model, await bootstrap(original.api), only_lead=lid)
        messages = world.data["messages"]
        def reply(mid, text):
            parent = list(messages.values())[-1]
            inbound(world, lid, buyer.channel, parent["thread_id"], mid, text, reply_to=parent["message_id"])
        await worker.sweep()
        assert len(messages) == 1
        reply("question", buyer.question)
        await worker.sweep()
        await worker.sweep()
        assert not any(world.data[k] for k in ("quotes", "orders", "holds", "eligibility-requests"))
        tasks = [a for a in world.data["activities"] if a["type"] == "follow_up_task"]
        if buyer.decision in {"stop", "review"}:
            assert len(messages) == 1 and len(tasks) == int(buyer.decision == "review")
            return
        assert not tasks and len(messages) == 2
        answer = list(messages.values())[-1]
        assert answer["channel"] == buyer.channel and answer["in_reply_to"] == "question"
        assert all(f in answer["text"].casefold().replace("i\u0307", "i") for f in buyer.expects), answer["text"]
        assert "?" not in answer["text"]
        if buyer.decision == "wait":
            reply("later", "Let me think about it." if buyer.language == "en" else "Biraz düşüneyim.")
            await worker.sweep()
            await worker.sweep()
            assert len(messages) == 2 and not world.data["orders"] and not world.data["quotes"]
            return
        reply("price", "Please send me a quote." if buyer.language == "en" else "Teklif istiyorum.")
        await worker.sweep()
        quote, = world.data["quotes"].values()
        offer = list(messages.values())[-1]
        assert quote["quote_id"] in offer["text"] and f'{quote["final_price_usd"]:.2f} USD' in offer["text"]
        assert not world.data["holds"]
        reply("buy", "Please place this order." if buyer.language == "en" else "Evet, siparişi onaylıyorum.")
        await worker.sweep()
        assert not world.data["orders"] and not world.data["holds"]
        world.data["approvals"]["recorded"] = dict(lead_id=lid, quote_id=quote["quote_id"])
        world.event("customer.approval_recorded", lid, payload=dict(approval_id="recorded",
                    quote_id=quote["quote_id"], message_id="buy"))
        worker = Worker(worker.api, worker.model, await bootstrap(worker.api), only_lead=lid)
        await worker.sweep()
        await worker.sweep()
        order, = world.data["orders"].values()
        assert order["quote_id"] == quote["quote_id"] and order["tier_id"] == card["interested_tier"]
        assert len(messages) == 3 and len(world.data["holds"]) == 1 and not world.data["audit"]
        assert not any(path.startswith("dev/") for _, path, _, _ in world.calls)


@pytest.mark.parametrize("question,expected", [
    ("When is the event?", ("2027-05-15", "2027-05-16")),
    ("İade politikası nedir?", ("%80", "30")),
    ("Has the venue been announced?", ("venue",)),
])
async def test_priced_buyer_can_acknowledge_information_without_booking(monkeypatch, question, expected):
    async with setup() as (world, worker):
        lead, offer, qid = await written_offer(world, worker, monkeypatch, "whatsapp")
        language = "English please. " if question.isascii() else ""
        inbound(world, lead, "whatsapp", offer["thread_id"], "question", language + question,
                reply_to=offer["message_id"])
        await elif_actor(worker).run()
        answer = list(world.data["messages"].values())[-1]
        assert all(f in answer["text"].lower() for f in expected) and qid not in answer["text"]
        inbound(world, lead, "whatsapp", offer["thread_id"], "thanks", "Yes", reply_to=answer["message_id"])
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == 2 and not world.data["orders"] and not world.data["holds"]
        inbound(world, lead, "whatsapp", offer["thread_id"], "order", "I confirm this order.", reply_to=offer["message_id"])
        await elif_actor(worker).run()
        assert len(world.data["orders"]) == 1


@pytest.mark.parametrize("repeat", [False, True])
async def test_voice_calendar_question_can_lead_to_requested_quote_but_repetition_is_bounded(monkeypatch, repeat):
    async with setup() as (world, worker):
        world.wa_reply = ""
        post = world.post
        turns = []
        def converse(route, body, headers, method):
            status, result = post(route, body, headers, method)
            if route == "simulations/start":
                result["next"]["text"] = "English please. When is the event?"
            elif route.endswith("/turns"):
                turns.append(body["text"])
                result["next"]["text"] = "When is the event?" if repeat else "Please send me a quote via WhatsApp."
            return status, result
        monkeypatch.setattr(world, "post", converse)
        state = await elif_actor(worker).run()
        await elif_actor(worker).run()
        assert 1 <= len(turns) <= 3 and all("2027-05-15" in t and "2027-05-16" in t for t in turns)
        assert all(not s["active"] for s in world.data["sessions"].values())
        assert bool(state.get("handoff")) == repeat
        assert len(world.data["quotes"]) == len(world.data["messages"]) == int(not repeat)
        assert not world.data["orders"]


async def test_followup_buyer_asks_question_before_choosing_channel_and_buying():
    async with setup() as (world, worker):
        world.wa_reply = "Etkinlik nerede yapılacak?"
        world.email_reply = ""
        actor = elif_actor(worker)
        await actor.run()
        answer = list(world.data["messages"].values())[-1]
        assert "mekân" in answer["text"].lower() and "USD" not in answer["text"]
        inbound(world, actor.lead_id, "whatsapp", answer["thread_id"], "ack", "Evet", reply_to=answer["message_id"])
        await actor.run()
        assert len(world.data["messages"]) == 2 and not world.data["holds"]
        inbound(world, actor.lead_id, "whatsapp", answer["thread_id"], "request", "Please send me a quote via email.",
                reply_to=answer["message_id"])
        await actor.run()
        offer = list(world.data["messages"].values())[-1]
        assert len(world.data["quotes"]) == 1 and offer["channel"] == "email" and "231.20 USD" in offer["text"]
        inbound(world, actor.lead_id, "email", offer["thread_id"], "buyer", "I confirm this order.", reply_to=offer["message_id"])
        await actor.run()
        assert len(world.data["orders"]) == 1


@pytest.mark.parametrize("change", ["new_dates", "new_venue", "invalid_dates", "refund_changed", "refund_conflict", "stale"])
async def test_answers_follow_published_facts_and_uncertainty_goes_to_one_review(monkeypatch, change):
    async with setup() as (world, worker):
        event, faq = world.seed["event"], world.seed["faq"]
        question = "When is the event?"
        if change == "new_dates":
            event.update(start_date="2028-11-02", end_date="2028-11-04")
        elif change == "new_venue":
            event["venue"] = "Demo Pavilion"
            question = "Has the venue been announced?"
        elif change == "invalid_dates":
            event["end_date"] = "2024-01-01"
        elif change in {"refund_changed", "refund_conflict"}:
            rule = next(row for row in faq if row["category"] == "Refund")
            if change == "refund_changed":
                rule["a"] = "Revision pending"
            else:
                faq.append({**rule, "a": "Revision pending"})
            question = "What is the ticket refund policy?"
        await bootstrap(worker.api)
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        if change == "stale":
            world.data["version"] += 1
        inbound(world, lead, "email", offer["thread_id"], "ask", "English please. " + question, reply_to=offer["message_id"])
        state = await elif_actor(worker).run()
        await elif_actor(worker).run()
        if change in {"new_venue", "new_dates"}:
            answer = list(world.data["messages"].values())[-1]["text"]
            assert all(t in answer for t in (("2028-11-02", "2028-11-04") if change == "new_dates" else ("Demo Pavilion",)))
            assert "2027-05" not in answer and "has not been announced" not in answer
        else:
            assert state.get("handoff") and len(world.data["messages"]) == 1
            assert sum(a["type"] == "follow_up_task" for a in world.data["activities"]) == 1
        assert not world.data["holds"] and not world.data["orders"]


@pytest.mark.parametrize("question,word", [
    ("When is the event?", "from"),
    ("Etkinlik nerede? In English please.", "venue"),
    ("When is the event? Türkçe lütfen.", "başlangıç"),
])
async def test_question_language_can_differ_from_contact_card(monkeypatch, question, word):
    async with setup() as (world, worker):
        lead, offer, _ = await written_offer(world, worker, monkeypatch)
        inbound(world, lead, "email", offer["thread_id"], "ask", question, reply_to=offer["message_id"])
        await elif_actor(worker).run()
        assert word in list(world.data["messages"].values())[-1]["text"].lower()
        assert not world.data["holds"] and not world.data["orders"]


async def test_wait_arriving_after_followup_price_request_prevents_sending_old_offer(monkeypatch):
    async with setup() as (world, worker):
        world.wa_reply = "Etkinlik nerede?"
        world.email_reply = ""
        actor = elif_actor(worker)
        await actor.run()
        answer = list(world.data["messages"].values())[-1]
        assert "mekân" in answer["text"]
        inbound(world, actor.lead_id, "whatsapp", answer["thread_id"], "request", "Please send me a quote via email.",
                reply_to=answer["message_id"])
        write = worker.api.write
        async def interrupt(action, body, ctx, intent, **kwargs):
            if action == "message" and body["channel"] == "email":
                inbound(world, actor.lead_id, "whatsapp", answer["thread_id"], "wait", "Let me think about it.",
                        reply_to=answer["message_id"])
            return await write(action, body, ctx, intent, **kwargs)
        monkeypatch.setattr(worker.api, "write", interrupt)
        await actor.run()
        assert len(world.data["messages"]) == 2 and not world.data["orders"] and not world.data["holds"]
