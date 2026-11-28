from functools import cache

import yaml

from agent.config import ROOT
from agent.core.models import Quote
from agent.core.offers import TICKET_NAMES


@cache
def templates(language: str):
    return yaml.safe_load((ROOT / "agent/llm/templates" / (language + ".yaml")).read_text(encoding="utf8"))


def message(act: str, language: str, quote: Quote | None = None, discussed=(), copy_version=1, *, tier_id=None):
    lang = "en" if language.startswith("en") else "tr"
    catalog = templates(lang)
    book = catalog
    if copy_version == 2:
        book = book["short"]
    tier = quote.tier_id if quote else tier_id or "pass_founder"
    if tier not in TICKET_NAMES or (quote and tier_id and tier != tier_id):
        raise ValueError("Unsupported or mismatched ticket for customer message")
    if tier in {"pass_community", "pass_student"}:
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
