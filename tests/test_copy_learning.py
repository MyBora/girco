from copy import deepcopy
import json

from agent.runtime import learning
from agent.runtime.actor import Journey
from agent.runtime.crm_view import export, render
from agent.runtime.store import Store
from test_m2 import elif_actor, setup


def test_trigger_allocation_replay_and_pilot_decision(tmp_path):
    path = tmp_path / "learning.sqlite"
    store = Store(path)
    cohort = ("dev-1", "pass_founder", "tr", 2)
    question = {"text": "Otel dahil mi?", "turn_id": "incoming"}

    def allocate(lead, key=cohort):
        return learning.assign(store.db, key, lead, question)

    def observe(lead, outcome):
        learning.finish(store.db, cohort[0], lead, 2, "yanıt", outcome)

    assert allocate("first") == ("discovery", "standard")
    observe("first", "repeat")
    store.close()
    store = Store(path)
    assert allocate("first") == ("discovery", "standard")
    assert allocate("first", (*cohort[:3], 3)) is None
    observe("first", "quote")
    assert allocate("elsewhere", ("dev-2", *cohort[1:]))[0] == "discovery"
    assert allocate("english", (*cohort[:2], "en", 2))[0] == "discovery"
    assert allocate("early", (*cohort[:3], 1))[0] == "discovery"
    assert allocate("student", (cohort[0], "pass_student", "tr", 2))[0] == "discovery"
    store.save(cohort[0], "student", {"stage": "stopped"}, "stopped")
    assert store.db.execute("SELECT outcome FROM travel_trials WHERE lead='student'").fetchone() == ("missing",)
    trials = []
    for pair in range(learning.PAIRS):
        arms = []
        for slot in range(2):
            lid = f"pilot-{pair}-{slot}"
            phase, arm = allocate(lid)
            assert phase == "pilot" and allocate(lid) == (phase, arm)
            arms.append(arm)
            trials.append((lid, arm))
        assert set(arms) == {"standard", "example"}
    assert allocate("waiting") == ("waiting", "standard")
    for lid, arm in trials:
        observe(lid, "quote" if arm == "example" else "other")
    assert allocate("next") == ("selected", "example")
    store.close()


def test_harm_uncertainty_and_mixed_replies():
    compare = learning.next_phase
    assert compare([("pilot", "standard", "other"), ("pilot", "example", "quote")] * 2)[0] == "pilot"
    bad = [("pilot", "standard", "other"), ("pilot", "example", "quote")] * (learning.PAIRS - 1)
    assert compare(bad + [("pilot", "standard", "other"), ("pilot", "example", "optout")]) == ("selected", "standard")
    assert compare(bad + [("pilot", "standard", "other"), ("pilot", "example", "missing")]) == ("incomplete", "standard")
    assert compare([("pilot", "standard", "other"), ("pilot", "example", "other")] * learning.PAIRS) == ("selected", "standard")
    assert learning.outcome("Lütfen beni aramayın.", "tr") == "optout"
    assert learning.outcome("Evet", "tr") == "other"
    assert learning.outcome("Bana programı gönderir misiniz?", "tr") != "quote"
    assert learning.outcome("Send a quote", "en") == "quote"
    assert learning.outcome("Send a quote. Only if the hotel is included.", "en") != "quote"
    assert learning.outcome("Teklif istiyorum. Fiyat uygunsa.", "tr") != "quote"
    assert learning.hotel_question("Is accommodation included?") and not learning.hotel_question("I booked my hotel.")


async def test_voice_uses_assigned_copy_and_crm_shows_reply(monkeypatch, tmp_path):
    path = tmp_path / "crm.sqlite"
    async with setup(path) as (world, worker):
        first = elif_actor(worker)
        api = worker.api
        def similar_lead(lid, name):
            lead = first.ctx.lead.model_copy(update={"id": lid, "name": name})
            world.data["leads"][lid] = {**deepcopy(world.data["leads"][first.lead_id]), "id": lid, "name": name}
            return Journey(api, worker.model, worker.run, lead, worker.tickets, worker.campaigns, True, wait_seconds=0)

        actor = similar_lead("test_hotel_2", "Deniz Örnek")
        control = similar_lead("test_hotel_3", "Ekin Örnek")
        calls = {a.lead_id: [] for a in (first, actor, control)}
        original = world.post

        def capture(path, body, headers, method):
            code, response = original(path, body, headers, method)
            if path.endswith("/turns"):
                lid = world.data["sessions"][path.split("/")[1]]["lead"]
                calls[lid].append(body["text"])
                if len(calls[lid]) == 2:
                    response["next"]["text"] = ("Otel dahil mi? Uçuş & otel ayrı mı?" if lid == first.lead_id
                                                else "Teklif istiyorum. WhatsApp üzerinden gönderin.")
            return code, response

        world.post = capture
        monkeypatch.setattr(learning, "randbelow", lambda _: 1)
        await first.run()
        await actor.run()
        await control.run()
        arm, result = api.store.db.execute("SELECT arm,outcome FROM travel_trials WHERE run=? AND lead=?",
                                           (api.run, actor.lead_id)).fetchone()
        assert (arm, result) == ("example", "quote")
        assert "otel rezervasyonu" not in calls[first.lead_id][1].lower()
        assert "otel rezervasyonu" in calls[actor.lead_id][1].lower()
        assert calls[first.lead_id][1] == calls[control.lead_id][1]
        html = render(api.store.db, api.run)
        assert "Seyahat itirazı" in html and "Otel dahil mi? Uçuş &amp; otel ayrı mı?" in html
        assert "Uçak ve otel dahil mi?" in html and html.count("<td>1/1</td>") == 2
        assert "1/8 çift tamamlandı" in html and f'href="#kayit-{actor.lead_id}"' in html
        records = api.store.db.execute("SELECT data FROM crm_records WHERE lead=?", (actor.lead_id,))
        assert any("Otel örneği" in json.loads(raw)["summary"] for raw, in records)
        await actor.run()
        assert len(calls[actor.lead_id]) == 2
        export(path, tmp_path / "seyahat-deneyi.html", api.run)


async def test_hidden_and_preexisting_journeys_preserve_copy():
    async with setup(kind="hidden", expected_kind="hidden") as (_, worker):
        await elif_actor(worker).run()
        assert not worker.api.store.db.execute("SELECT 1 FROM travel_trials").fetchone()
        with worker.api.store.db:
            worker.api.store.db.execute("DROP TABLE travel_trials")
        assert "Seyahat itirazı deneyi" not in render(worker.api.store.db, worker.api.run)
    async with setup() as (_, worker):
        actor = elif_actor(worker)
        del actor.s["travel_pilot"]
        actor.save("start")
        await elif_actor(worker).run()
        assert not worker.api.store.db.execute("SELECT 1 FROM travel_trials").fetchone()
