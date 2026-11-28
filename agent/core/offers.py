from datetime import datetime
from decimal import Decimal
import re


SUPPORTED_TIERS = {"founder": "pass_founder", "operator": "pass_community",
                   "student": "pass_student", "investor": "pass_investor"}
TICKET_NAMES = {"pass_founder": "Founder Pass", "pass_community": "Community Pass",
                "pass_student": "Student Pass", "pass_investor": "Investor Pass"}
REVIEW_TIERS = {"pass_student", "pass_investor"}


def serves(lead):
    return SUPPORTED_TIERS.get(lead.segment) == lead.interested_tier


def mentions_other_pass(text, tier_id):
    names = re.findall(r"\b(founder|community|student|investor)\s+pass\b", text.casefold())
    return any(f"pass_{name}" != tier_id for name in names)


def campaign_for_founder(campaigns, lead, now, unit_price):
    """Rank published discounts for one ticket. Only the server quote is shown."""
    price = Decimal(str(unit_price))
    best_code, best_saving = None, Decimal(0)
    for c in campaigns:
        countries = c["eligible_residence_countries"]
        if (lead.interested_tier not in c["eligible_tiers"] or countries and lead.location.get("country") not in countries
                or not datetime.fromisoformat(c["starts_at"]) <= now <= datetime.fromisoformat(c["ends_at"])):
            continue
        value = Decimal(str(c["value"]))
        if c["discount_type"] == "percentage":
            saving = price * value / 100
        elif c["discount_type"] == "fixed_usd":
            saving = min(price, value)
        else:
            continue
        if saving > best_saving:
            best_code, best_saving = c["code"], saving
    return best_code
