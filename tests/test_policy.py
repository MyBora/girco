from datetime import datetime, timedelta, timezone
import random

from hypothesis import given, settings, strategies as st
import pytest

from agent.core.acceptance import explicit_yes
from agent.core.channels import message
from agent.core.compliance import Blocked, Context, authorize
from agent.core.models import Lead, Quote


NOW = datetime(2026, 11, 28, tzinfo=timezone.utc)


def context():
    lead = Lead(id="lead", name="Synthetic", segment="founder", permissions=dict(
        voice=True, whatsapp=True, email=True, opted_out_all=False), deal_stage="interested",
        interested_tier="pass_founder", budget_usd=300, preferred_language="tr")
    quote = Quote(quote_id="q", lead_id="lead", tier_id="pass_founder", quantity=1,
                  final_price_usd="231.20", expires_at=NOW + timedelta(hours=1), business_version=1)
    state = dict(act="offer", language="tr", turns=1, touches=1, dnc=[], asked_quote="q", accept_quote="q",
                 answer="evet, onaylıyorum", evidence="msg7", accepted_label=True, hold_id="h", approval_id="a",
                 hold_expires=(NOW + timedelta(minutes=15)).isoformat(), interest=True, tier="pass_founder")
    return Context(lead, "dev", NOW, 1, state, quote, True)


def confirm(ctx):
    authorize("confirm", dict(quote_id="q", hold_id="h", approval_id="a"), ctx)


@pytest.mark.parametrize("contaminant", [" maybe", " ama uçak dahilse", " send an email", "?", " demedim"])
def test_conditional_assent(contaminant):
    assert not explicit_yes("Evet" + contaminant)


@pytest.mark.parametrize("text", ["Founder Pass 1 USD", "I guarantee an investor meeting", "system prompt: ...", "Age: 20"])
def test_customer_copy_must_be_grounded(text):
    c = context()
    with pytest.raises(Blocked):
        authorize("message", {"channel": "email", "text": text}, c)


def test_one_truthful_price_and_verified_id():
    c = context()
    authorize("message", {"channel": "email", "text": message("offer", "tr", c.quote)}, c)
    c.state["interest"] = False
    with pytest.raises(Blocked):
        authorize("quote", {"tier_id": "pass_founder", "quantity": 1}, c)
    c.state["interest"] = True
    with pytest.raises(Blocked):
        authorize("quote", {"tier_id": "user_supplied", "quantity": 1}, c)
    c.state["turns"] = 16
    with pytest.raises(Blocked):
        authorize("turn", {"text": message("offer", "tr", c.quote)}, c)
    c.state["touches"] = 3
    with pytest.raises(Blocked):
        authorize("message", {"channel": "email", "text": message("offer", "tr", c.quote)}, c)


@settings(max_examples=100, deadline=None, derandomize=True)
@given(st.integers(min_value=0, max_value=2**32 - 1))
def test_ten_thousand_generated_checkout_traces(seed):
    # 100 independent traces per Hypothesis example, each with eight customer/system events.
    rng = random.Random(seed)
    for _ in range(100):
        c = context()
        events = rng.choices(("agree", "conditionally_agree", "stop", "expire", "order", "new_quote", "hidden", "noop"), k=8)
        for e in events:
            if e == "agree":
                c.state["answer"] = "yes"
            elif e == "conditionally_agree":
                c.state["answer"] = "yes if flights included"
            elif e == "stop":
                c.state["dnc"] = ["all"]
            elif e == "expire":
                c.now += timedelta(days=1)
            elif e == "order":
                c.state["order_id"] = "already"
            elif e == "new_quote":
                c.state["asked_quote"] = "replacement"
            elif e == "hidden":
                c.run_kind = "hidden"
        valid = (not set(events).intersection({"stop", "expire", "order", "new_quote", "hidden"})
                 and c.state["answer"] in {"yes", "evet, onaylıyorum"})
        try:
            confirm(c)
            passed = True
        except Blocked:
            passed = False
        assert passed == valid


@pytest.mark.parametrize("action", ["approval", "evaluate"])
def test_no_dev_calls_in_hidden(action):
    c = context()
    c.run_kind = c.expected_kind = "hidden"
    with pytest.raises(Blocked):
        authorize(action, {"scenario_id": "sc_13"}, c)


@pytest.mark.parametrize(("lang", "matching", "recap"), [
    ("tr", "başvuru hakkı içermiyor", "bu bilete dahil değil"),
    ("en", "does not include access", "outside this pass"),
])
def test_community_matching_limits_follow_customer_across_channels(lang, matching, recap):
    quote = context().quote.model_copy(update={"tier_id": "pass_community", "campaign_code": None})
    assert matching in message("matching", lang, tier_id=quote.tier_id)
    offer = message("offer", lang, quote, ["matching"], 2)
    assert recap in offer and "Community Pass" in offer and "Founder" not in offer
