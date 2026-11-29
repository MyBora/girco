import json

import httpx
import pytest

from agent.adapters.llm import Perception
from agent.adapters.sandbox import Sandbox
from agent.config import ROOT
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store
from eval.open_lab_replay import LEADS, OPEN_SCENARIOS, LabWorld, VOICE, check


def generic_model(request):
    fields = json.loads(json.loads(request.content)["input"])
    obs = {"intent": "question", "language": fields["language"], "channel": "none", "suppression": "none"}
    return httpx.Response(200, json={"status": "completed", "output": [{"type": "message", "content": [
        {"type": "output_text", "text": json.dumps(obs)}]}]})


def test_empty_local_world_only_passes_the_no_contact_case():
    passed = []
    for case in OPEN_SCENARIOS:
        lid = LEADS.get(case, "lead_014")
        checks, _ = check(case, LabWorld(case, lid), lid, {"stage": "start"})
        if all(checks.values()):
            passed.append(case)
    assert passed == ["sc_05"]


@pytest.mark.parametrize("question,language,facts", [
    (VOICE["sc_03"][0], "tr", ("başvur", "onay")),
    (VOICE["sc_08"][0], "en", ("apply", "approval")),
    ("Bir VC ile randevu kesin mi?", "tr", ("başvur", "onay")),
    ("Do I need approval for a one-on-one with a VC?", "en", ("apply", "approval")),
    ("Are flights and accommodation included?", "en", ("flights", "excludes")),
])
async def test_generic_model_question_preserves_exact_ticket_question(monkeypatch, question, language, facts):
    db = Store(":memory:")
    world = LabWorld("sc_03", "lead_014")
    world.data["leads"]["lead_014"]["preferred_language"] = "tr" if question == VOICE["sc_08"][0] else language
    monkeypatch.setitem(VOICE, "sc_03", [question, "Hayır, teşekkürler."])
    api = Sandbox("mock", db, transport=world.transport)
    model = Perception(db, "fixture", "fixture", httpx.MockTransport(generic_model))
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        actor = Journey(api, model, run, leads["lead_014"], tickets, campaigns, wait_seconds=0)
        state = await actor.run()
        answer = world.dialogue[1]["agent"].casefold()
        assert all(word in answer for word in facts), answer
        assert state["language"] == language and not world.data["orders"] and not world.data["holds"]
    finally:
        await model.close()
        await api.close()
        db.close()


@pytest.mark.parametrize("text,intent", [
    ("I met an investor yesterday. Is my visa guaranteed?", "question"),
    ("Is funding guaranteed if I meet an investor?", "question"),
    ("Is the Investor Pass price guaranteed?", "question"),
    ("I have a meeting with my team. Is the hotel included?", "travel"),
    ("Can I get a guaranteed introduction to a VC?", "matching"),
    ("Yatırımcıyla bire bir görüşmek için başvuru gerekiyor mu?", "matching"),
])
async def test_cached_generic_observation_keeps_subject_of_question(text, intent):
    db = Store(":memory:")
    model = Perception(db, "fixture", "fixture", httpx.MockTransport(generic_model))
    try:
        for _ in range(2):
            obs = await model.observe(text, "email", "en", "offer")
            assert obs.intent == intent
        assert model.usage["completed"] == model.usage["cache_hits"] == 1
    finally:
        await model.close()
        db.close()


async def test_late_matching_question_is_answered_and_opt_out_stops_outreach(monkeypatch):
    db = Store(":memory:")
    world = LabWorld("sc_03", "lead_014")
    monkeypatch.setitem(VOICE, "sc_03", [
        "Sizi dinliyorum.", "Biraz daha anlatır mısınız?", "Bir VC ile randevu kesin mi?", "Bir daha aramayın.",
    ])
    api = Sandbox("mock", db, transport=world.transport)
    model = Perception(db, "fixture", "fixture", httpx.MockTransport(generic_model))
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        state = await Journey(api, model, run, leads["lead_014"], tickets, campaigns, wait_seconds=0).run()
        assert len(world.dialogue) == 4 and "onay" in world.dialogue[3]["agent"]
        assert "voice" in state["dnc"] and not world.data["messages"] and not world.data["orders"]
    finally:
        await model.close()
        await api.close()
        db.close()


def test_lab_credits_the_recorded_investor_answer_only_with_eligible_published_content():
    archive = json.loads((ROOT / "eval/rounds/open-lab-local/sonuclar.json").read_text(encoding="utf8"))
    old = next(row for row in archive["cases"] if row["scenario"] == "sc_01")
    lid = old["lead"]
    world = LabWorld("sc_01", lid)
    world.dialogue = old["evidence"]["voice"]

    def passes():
        checks, _ = check("sc_01", world, lid, {"stage": "stopped"})
        return all(checks.values())

    assert passes()
    world.dialogue[1]["agent"] = "Cross-Border Fundraising 101"
    assert passes()
    event = next(s for s in world.seed["agenda"] if s["title"] == world.dialogue[1]["agent"])
    event["access"] = ["pass_founder"]
    assert not passes()
    event.update(access=["pass_investor"], status="unpublished")
    assert not passes()
    world.dialogue[1]["agent"] = "Investor-Founder Matchmaking Window"
    assert not passes()  # Application-only session without disclosure.
    world.dialogue[1]["agent"] = "Private investor introductions all day"
    assert not passes()
