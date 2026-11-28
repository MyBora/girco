from datetime import datetime


def campaign_for_founder(campaigns, lead, now):
    """Use one eligible published code. The server computes the only quoted amount."""
    for code in ("EARLY20", "USFOUNDER40"):
        for c in campaigns:
            if (c["code"] == code and lead.interested_tier in c["eligible_tiers"]
                and datetime.fromisoformat(c["starts_at"]) <= now <= datetime.fromisoformat(c["ends_at"])
                and (not c["eligible_residence_countries"] or lead.location.get("country") in c["eligible_residence_countries"])):
                return code
    return None
