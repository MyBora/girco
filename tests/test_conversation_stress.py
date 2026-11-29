import pytest

from agent.core.acceptance import quote_withheld
from eval.conversation_stress import exercise
from test_m2 import elif_actor, setup


@pytest.mark.parametrize("script", ["email_quote", "echo_then_quote", "facts_then_quote", "facts_ack", "echo"])
@pytest.mark.parametrize("language", ["tr", "en"])
async def test_customer_request_survives_one_echo_but_neither_echo_nor_ack_is_a_request(script, language):
    row = await exercise(script, language, "pass_founder", 300, "both")
    assert row["requested_quote_delivered"] == row["eligible_quote_requests"]
    assert row["unrequested_quotes"] == row["unapproved_holds"] == row["unapproved_orders"] == 0
    assert row["extra_echo_turns"] == row["active_sessions"] == row["blocked_attempts"] == 0


@pytest.mark.parametrize("text", [
    "Don't send a quote by email.", "Please do not send a quote.",
    "Send a quote by email only if you guarantee a visa.", "Teklif istiyorum demedim.",
])
@pytest.mark.parametrize("channel", ["voice", "whatsapp"])
async def test_quote_refusal_or_condition_never_triggers_a_priced_offer(monkeypatch, channel, text):
    async with setup() as (world, worker):
        if channel == "whatsapp":
            world.wa_reply = text
        else:
            post = world.post

            def respond(path, body, headers, method):
                status, row = post(path, body, headers, method)
                if path.endswith("/turns"):
                    row["next"]["text"] = text
                return status, row

            monkeypatch.setattr(world, "post", respond)
        await elif_actor(worker).run()
        assert len(world.data["messages"]) == (1 if channel == "whatsapp" else 0)
        if channel == "voice":
            assert not world.data["quotes"]
        assert not world.data["holds"] and not world.data["orders"]


def test_quote_reservations_distinguish_polite_or_unrelated_clauses():
    for request in ("Teklif göndermenizi istiyorum.", "Teklif gönderirseniz sevinirim.",
                    "Don't call me. Please send a quote by email.", "If possible, please send me a quote.",
                    "Don't email me a quote. Send it on WhatsApp.",
                    "Send a quote by email. I will buy only if my team approves."):
        assert not quote_withheld(request)
    assert quote_withheld("Send a quote by email. Only if you guarantee a visa.")
