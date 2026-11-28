from datetime import datetime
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


def campaign_for_founder(campaigns, lead, now):
    """Use one eligible published code. The server computes the only quoted amount."""
    for code in ("EARLY20", "USFOUNDER40"):
        for c in campaigns:
            if (c["code"] == code and lead.interested_tier in c["eligible_tiers"]
                and datetime.fromisoformat(c["starts_at"]) <= now <= datetime.fromisoformat(c["ends_at"])
                and (not c["eligible_residence_countries"] or lead.location.get("country") in c["eligible_residence_countries"])):
                return code
    return None
