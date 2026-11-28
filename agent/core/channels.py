from functools import cache

import yaml

from agent.config import ROOT
from agent.core.models import Quote


@cache
def templates(language: str):
    return yaml.safe_load((ROOT / "agent/llm/templates" / (language + ".yaml")).read_text(encoding="utf8"))


def message(act: str, language: str, quote: Quote | None = None, discussed=(), copy_version=1):
    lang = "en" if language.startswith("en") else "tr"
    book = templates(lang)
    if copy_version == 2:
        book = book["short"]
    template = book[act]
    if "travel" in discussed and (act == "follow" or (act == "offer" and copy_version == 1)):
        template = book["travel_recap"] + " " + template
    if act == "offer" and "matching" in discussed:
        template = book["matching_recap"] + " " + template
    if act not in {"offer", "clarify"}:
        return template
    if quote is None or quote.tier_id != "pass_founder":
        raise ValueError("Founder quote required")
    code = f" ({quote.campaign_code})" if quote.campaign_code else ""
    summary = f"{quote.quantity} × Founder Pass, {quote.final_price_usd:.2f} USD{code}, "
    return template.format(summary=summary, quote_id=quote.quote_id)
