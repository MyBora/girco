from agent.core.acceptance import asks_ticket_price, explicit_yes
from agent.runtime.event_loop import KNOWN, current_customer_answer
from agent.runtime.store import Store


def test_hosted_reply_is_linked_to_its_own_offer_and_opt_out_is_durable(tmp_path):
    store = Store(tmp_path / "journal.sqlite")
    def event(seq, kind, **payload):
        return {"event_id": f"evt_{seq}", "event_type": "message." + kind, "lead_id": "lead",
                "run_id": "run", "sequence": seq, "payload": {"channel": "whatsapp", "thread_id": "t", **payload}}
    prompt = {"thread_id": "t", "message_id": "offer", "channel": "whatsapp"}
    store.ingest("run", [event(1, "queued", message_id="offer"),
                         event(2, "received", message_id="yes", in_reply_to="offer", direction="inbound",
                               sender="synthetic_customer_ai", text="Yes")], "2", KNOWN)
    history = store.history("run", "lead")
    assert current_customer_answer(history, "yes", prompt)
    assert not current_customer_answer(history, "yes", {**prompt, "thread_id": "other"})
    store.ingest("run", [event(3, "received", message_id="stop", direction="inbound",
                               sender="synthetic_customer_ai", text="Do not contact me again")], "3", KNOWN)
    assert not current_customer_answer(store.history("run", "lead"), "yes", prompt)
    assert store.suppressed("run", "lead") == {"all"}
    store.close()


def test_price_inquiry_and_purchase_decision_are_distinct():
    question = "How much is it? Is there any discount?"
    answer = "Bu fiyat uygun. Evet, almak istiyorum, devam edelim."
    assert asks_ticket_price(question)
    assert not explicit_yes(question)
    assert explicit_yes(answer)
    assert not explicit_yes(answer + " Ama vize çıkarsa.")
    assert not asks_ticket_price(question + " Please don't send a quote.")
