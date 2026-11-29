from functools import cache

import yaml

from agent.config import ROOT
from agent.core.event_facts import event_answer
from agent.core.models import Quote
from agent.core.offers import TICKET_NAMES


MATCHING_BENEFITS = {"pass_founder": "Founder Sessions", "pass_investor": "Investor Lounge"}


@cache
def templates(language: str):
    return yaml.safe_load((ROOT / "agent/llm/templates" / (language + ".yaml")).read_text(encoding="utf8"))


def closing_prompt(state):
    key = "wa_offer" if state.get("closing_channel") == "whatsapp" else "email"
    return state.get(key) or {}


def offer_channel(state):
    if state.get("closing_channel") == "whatsapp":
        return "whatsapp"
    return "email" if state.get("wa") else state.get("offer_channel", "whatsapp")


def message_language(act, state):
    if act == "program" and state.get("program_language"):
        return state["program_language"]
    if act in {"travel", "matching", "event_info"} and state.get("pending_fact"):
        return state["pending_fact"]["language"]
    request = state.get("quote_translation") or {}
    if (act in {"offer", "clarify"} and request.get("language") and request.get("round") == state.get("round")
            and request.get("channel") == state.get("closing_channel", "email")):
        return request["language"]
    return state["language"]


def journey_message(act, state, quote=None, *, agenda=(), business_version=None, event_facts=None):
    version = state.get("copy_version", 1)
    language = message_language(act, state)
    discussed = state.get("discussed", ())
    if act == "event_info":
        question = state.get("pending_fact") or state.get("next_turn") or {}
        catalog = templates("en" if language.startswith("en") else "tr")
        return event_answer(question.get("text", ""), catalog["event_facts"], event_facts, business_version)
    if act == "written_intro":
        catalog = templates("en" if language.startswith("en") else "tr")
        return catalog["written_intro"] + " " + catalog["written_question"][state["tier"]]
    if act == "quote_invite":
        return templates("en" if language.startswith("en") else "tr")["quote_after_travel"].format(ticket=TICKET_NAMES[state["tier"]])
    if act == "fit" and state.get("travel_offer_turn") and state["travel_offer_turn"] == state["turns"] + 1:
        return templates("en" if language.startswith("en") else "tr")["quote_after_travel"].format(
            ticket=TICKET_NAMES[state["tier"]])
    if act in {"community_option", "budget_question"}:
        return templates("en" if language.startswith("en") else "tr")[act]
    if act == "list_price":
        return templates("en" if language.startswith("en") else "tr")[act].format(
            ticket=TICKET_NAMES[state["tier"]], price=state["list_price"])
    text = message(act, language, quote, discussed, version, tier_id=state.get("tier", "pass_founder"), agenda=agenda)
    if act in {"travel", "matching"} and state.get("facts_only") and text.endswith("?"):
        facts, boundary, _ = text.rpartition(". ")
        if boundary:
            return facts + "."
    if version >= 3:
        catalog = templates("en" if language.startswith("en") else "tr")
        if act == "open":
            return catalog["market_open"].get(state.get("lead_market"), text)
        if (version >= 4 and act == "matching" and business_version is not None
                and state.get("catalog_version") == business_version
                and MATCHING_BENEFITS.get(state.get("tier")) in state.get("ticket_includes", ())):
            return catalog["matching_value"][state["tier"]] + " " + text
        trial = state.get("travel_trial", {})
        if act == "travel" and trial.get("arm") == "example" and trial["turn"] == state["turns"] + 1:
            return catalog["travel_budget_example"]
        if act == "offer" and "travel" in discussed and not state.get("travel_recap_sent"):
            return catalog["short"]["travel_recap"] + " " + text
    return text


def message(act: str, language: str, quote: Quote | None = None, discussed=(), copy_version=1, *, tier_id=None, agenda=()):
    lang = "en" if language.startswith("en") else "tr"
    catalog = templates(lang)
    book = catalog
    if copy_version >= 2:
        book = book["short"]
    tier = quote.tier_id if quote else tier_id or "pass_founder"
    if tier not in TICKET_NAMES or (quote and tier_id and tier != tier_id):
        raise ValueError("Unsupported or mismatched ticket for customer message")
    if act == "program":
        intro = catalog["program_intro"].format(ticket=TICKET_NAMES[tier])
        lines = [intro]
        length = len(intro)
        for item in agenda:
            if tier not in item.get("access", ()) or item.get("status") not in {"demo_confirmed", "application_required"}:
                continue
            entry = f'{item["date"]} {item["start"]} · {item["title"]}'
            if item["status"] == "application_required":
                entry += " (" + catalog["program_application"] + ")"
            if length + len(entry) + 1 > 4000:
                break
            lines.append(entry)
            length += len(entry) + 1
        return "\n".join(lines) if len(lines) > 1 else catalog["program_unavailable"]
    if tier != "pass_founder":
        book = {**catalog["short"], **catalog[tier.removeprefix("pass_")]}
    template = book[act]
    if "travel" in discussed and (act == "follow" or (act == "offer" and copy_version == 1)):
        template = book["travel_recap"] + " " + template
    if act == "offer" and "matching" in discussed:
        template = book["matching_recap"] + " " + template
    if act not in {"offer", "clarify"}:
        return template
    if quote is None:
        raise ValueError("Verified quote required")
    code = f" ({quote.campaign_code})" if quote.campaign_code else ""
    summary = f"{quote.quantity} × {TICKET_NAMES[tier]}, {quote.final_price_usd:.2f} USD{code}, "
    return template.format(summary=summary, quote_id=quote.quote_id)
