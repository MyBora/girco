from datetime import datetime
from decimal import Decimal
import re

from agent.core.acceptance import asks_ticket_price, explicit_quote_request, normalize, program_request, ticket_question_topic

SUPPORTED_TIERS = {"founder": "pass_founder", "operator": "pass_community",
                   "student": "pass_student", "investor": "pass_investor"}
TICKET_NAMES = {"pass_founder": "Founder Pass", "pass_community": "Community Pass",
                "pass_student": "Student Pass", "pass_investor": "Investor Pass"}
REVIEW_TIERS = {"pass_student", "pass_investor"}
COUNTS = {word: n for n, words in enumerate((
    ("zero", "sıfır"), ("one", "bir"), ("two", "iki"), ("three", "üç"), ("four", "dört"),
    ("five", "beş"), ("six", "altı"), ("seven", "yedi"), ("eight", "sekiz"), ("nine", "dokuz"), ("ten", "on")
)) for word in words}
NUMBER = (r"(?:[+-]?\d+(?:[.,]\d+)?|" + "|".join(COUNTS)
          + r"|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|"
            r"forty|fifty|sixty|seventy|eighty|ninety|hundred|yirmi|otuz|kırk|elli|altmış|yetmiş|seksen|doksan|yüz)")
TICKET = r"(?:bilet\w*|kişilik|tickets?|seats?|passes|(?:founder|student|investor|community) pass(?:es)?)"
QUANTITY = re.compile(rf"(?<![\w.])({NUMBER}(?:[ -]{NUMBER})*)\s+(?:adet\s+)?({TICKET})\b")


def requested_quantity(text):
    """An explicit ticket count, None for no count, or zero when staff must clarify it."""
    t = normalize(text)
    if re.search(rf"(?<!\w)(?:{NUMBER}\s*(?:to|ila|ile|[-–—])\s*{NUMBER}|between {NUMBER} and {NUMBER})"
                 rf"\s+(?:adet\s+)?{TICKET}\b", t):
        return 0
    counts = set()
    for match in QUANTITY.finditer(t):
        value, noun = match.groups()
        before, after = t[:match.start()], t[match.end():]
        # A previously bought or explicitly excluded count is not part of today's order.
        # Evaluate each mention separately so a later actual request keeps its own count.
        if (re.search(r"\b(?:bought|purchased|booked|already (?:have|has)|not|instead of|rather than|"
                      r"(?:don't|don’t|do not|does not|doesn't) (?:want|need))\s+$", before)
                or re.match(r"\s+(?:zaten )?(?:aldı[mkn]?|almıştım|almıştık|değil|istemiyorum|yerine)\b", after)):
            continue
        if re.search(r"\b(?:up to|at (?:least|most)|about|roughly|approximately|around|"
                     r"en (?:az|fazla|çok)|yaklaşık|tahminen) $", before):
            return 0
        # Turkish 'on' is ten. In English 'on tickets' is a prepositional phrase.
        if value == "on" and not (noun.startswith(("bilet", "kişilik")) or re.search(r"\biçin\b", t)):
            continue
        count = int(value) if re.fullmatch(r"[+-]?\d{1,3}", value) else COUNTS.get(value, 0)
        counts.add(count)
    if counts:
        if len(counts) != 1 or re.search(rf"{NUMBER}\s*(?:or|veya|ya da|/|–|-)\s*{NUMBER}", t):
            return 0
        return counts.pop()
    if re.search(r"\b(?:group (?:tickets?|booking|quote)|grup (?:bileti|teklifi)|toplu bilet)\b", t):
        return 0
    return None


def serves(lead):
    return SUPPORTED_TIERS.get(lead.segment) == lead.interested_tier


def stated_budget(text):
    """Only a declared total USD cap, never a ticket price or a currency conversion."""
    t = normalize(text)
    # Keep a declarative limit when a separate sentence asks about the event.
    # Never strip a qualifier, correction, second amount or competing limit.
    statement, boundary, followup = t.partition(". ")
    if (boundary and followup.endswith("?") and not re.search(
            r"[\d$€£.!;]|\b(?:budget|limit|bütçe\w*|sınır\w*|if|unless|per|each|instead|eğer|kişi|başına)\b", followup)
            and (asks_ticket_price(followup) or ticket_question_topic(followup)
                 or explicit_quote_request(followup) or program_request(followup))):
        t = statement
    if re.search(r"kişi başı|bilet başı|per (?:person|ticket)|each|\?|€|£|\b(?:eur|gbp|try|tl)\b|"
                 r"\b(?:if|unless|hotel|travel|flight|otel|uçak|seyahat|eğer)\b|değil|\bnot\b", t):
        return None
    amount = r"(\d{1,7}(?:[.,]\d{1,2})?)"
    money = rf"(?:(?:\$\s*|\busd\s+){amount}\b(?![.,]\d)|{amount}\s*(?:usd|dolar|dollars?)\b)"
    match = re.search(r"\b(?:(?:toplam )?(?:sınırım|limitim|bütçem(?:iz)?)|"
                      r"(?:my|our) (?:total )?(?:budget|limit))\s*(?:is\s+|of\s+|en fazla\s+|[:=]\s*)?"
                      + money, t)
    if not match or len(re.findall(money, t)) != 1:
        return None
    # A spaced thousands group or a range is not a single stated cap.
    if re.match(r"\s+(?:\d|thousand\b|million\b|bin\b|milyon\b)|\s*(?:[-–—/]|\b(?:to|or|veya|ya da|ile)\b)\s*\d", t[match.end():]):
        return None
    return Decimal((match[1] or match[2]).replace(",", "."))


def mentions_other_pass(text, tier_id):
    names = re.findall(r"\b(founder|community|student|investor)\s+pass\b", text.casefold())
    return any(f"pass_{name}" != tier_id for name in names)


def campaign_for_founder(campaigns, lead, now, unit_price, quantity=1):
    """Rank published discounts for this order. Only the server quote is shown."""
    price = Decimal(str(unit_price)) * quantity
    best_code, best_saving = None, Decimal(0)
    for c in campaigns:
        countries = c["eligible_residence_countries"]
        if (not c.get("active", True) or lead.interested_tier not in c["eligible_tiers"]
                or countries and lead.location.get("country") not in countries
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


def better_quoted_campaign(quote):
    best = max(quote.get("eligible_campaigns") or (), key=lambda row: Decimal(str(row["discount_usd"])), default=None)
    if best and Decimal(str(best["discount_usd"])) > Decimal(str(quote.get("discount_usd", 0))):
        return best["code"]
    return None
