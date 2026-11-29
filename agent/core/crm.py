from datetime import datetime
from decimal import Decimal
import re

from agent.core.acceptance import normalize
from agent.core.event_facts import event_service_review, refund_question
from agent.core.privacy import MASK


STAGES = ("new", "contacted", "interested", "qualified", "proposal_sent")

WRONG_RECIPIENT = "İletişim kaydının doğru kişiye ait olduğunu ekip doğrulasın"
EXISTING_TICKET = "Müşteri bu etkinlik için bileti olduğunu belirtti. Ekip sipariş kaydını doğrulasın"


def contact_review_reason(text):
    """Only direct statements about this recipient or this event warrant suspending sales."""
    text = normalize(text).replace("’", "'")
    if text in {"i already have my ticket", "i already have a ticket", "zaten biletim var", "biletim zaten var"}:
        return EXISTING_TICKET
    clauses = re.split(r"[.!;]\s+|,\s+(?=please\b|lütfen\b)", text)
    for clause in clauses:
        clause = re.sub(r"^(?:sorry|pardon|üzgünüm)[, ]+", "", clause)
        if re.fullmatch(r"(?:(?:you(?:'ve| have) (?:got|reached)|you (?:have|reached|called)) the )?"
                        r"wrong (?:person|number|recipient)|"
                        r"yanlış (?:numara(?:yı aradınız)?|kişiye (?:yazdınız|ulaştınız)|kişiyi aradınız)", clause):
            return WRONG_RECIPIENT
        if re.fullmatch(r"(?:please )?(?:contact|call|e-?mail|message|text) (?:my|our) "
                        r"(?:colleague|assistant|manager|friend|partner|coworker) instead|"
                        r"(?:lütfen )?benim yerime (?:iş )?arkadaşıma (?:yazın|ulaşın)", clause):
            return WRONG_RECIPIENT
        if re.fullmatch(r"i (?:already have|(?:have )?already (?:bought|booked)) "
                        r"(?:a|my) (?:ticket|pass) for this event|"
                        r"bu etkinlik için (?:zaten )?(?:biletim var|biletimi (?:zaten )?aldım)", clause):
            return EXISTING_TICKET
    return None


def advance_stage(current, requested):
    if current not in STAGES:
        return False
    return requested == "not_interested" or requested in STAGES[STAGES.index(current) + 1:]


def handoff_reason(text):
    text = normalize(text).replace("’", "'")
    if reason := event_service_review(text):
        return reason
    if MASK in text or re.search(r"kartımdan|ödeme (?:linki|bağlantısı|adımı|bilgileri)|nasıl öde|"
                                 r"\b(?:how (?:can|do) i pay|payment (?:link|details)|charged my card|"
                                 r"when (?:will|is) my card)\b", text):
        return "Ödeme sorusunu ekip değerlendirsin"
    for clause in re.split(r"[.!;]|\b(?:but|ama|ancak)\b", text):
        if re.search(r"\b(?:no|not|never|don't|without)\b|n't\b|istemiyorum|gerekmiyor|gerek yok|istemiyoruz", clause):
            continue
        terms = (r"\b(?:özel fatura|kurumsal fatura|şirket(?:imiz)? adına (?:özel )?fatura|"
                 r"satın alma (?:emri|siparişi)|kurumsal sözleşme|özel grup (?:anlaşması|indirimi)|"
                 r"purchase order|corporate (?:invoice|contract)|custom (?:invoice|contract|group discount)|"
                 r"invoice (?:for|to) (?:our|my) company|pay (?:by|with) (?:a )?po|"
                 r"(?:need|require|accept|issue|use) (?:a |our )?po|po ile ödeme)\b")
        if re.search(terms, clause) and re.search(
                r"\?|istiyor|gerek|lazım|talep|düzenle|kesebilir|çalışıyor|kabul ed|"
                r"\b(?:can|could|need|require|request|accept|issue|send|please|must)\b", clause):
            return "Kurumsal satın alma veya özel fatura talebini ekip değerlendirsin"
    if any(phrase in text for phrase in ("istemiyorum", "don't", "do not", "do not want", "never mind")):
        return None
    if re.search(r"(?:insanla|temsilci(?:si)?(?:yle| ile))\s+(?:konuşmak|görüşmek)|temsilciye bağla|"
                 r"\btemsilci(?:si)?(?:ne|ye) (?:aktar|bağla|ilet)\w*|"
                 r"müşteri temsilcisi istiyorum|(?:speak|talk|connect me)\s+(?:to|with)\s+(?:a |an )?"
                 r"(?:human|person|representative)\b|human agent please", text):
        return "Müşteri bir ekip üyesi istedi"
    for clause in re.split(r"[.?!;]", text):
        clause = clause.strip()
        if refund_question(clause):
            continue
        if (any(phrase in clause for phrase in ("iade istiyorum", "iptal etmek istiyorum", "cancel my order",
                                                "cancel my ticket", "i want a refund", "refund my order"))
                or re.fullmatch(r"(?:lütfen )?(?:biletimi|siparişimi) iptal (?:et|edin)(?: lütfen)?", clause)):
            return "Müşteri iade veya iptal işlemi istedi"
    return None


def card_patch(lead, record, verified_question=None):
    changes = {}
    for field, value in record["fields"].items():
        if lead.partial_crm and field not in lead.model_fields_set:
            # A pristine projected card can take the buyer's own verified question.
            # Any intervening team edit advances its version; preserve those changes.
            if field == "key_objection" and value == verified_question and lead.version == 1:
                changes[field] = value
            continue
        current = getattr(lead, field)
        if field == "deal_stage":
            if advance_stage(current, value):
                changes[field] = value
        elif field == "budget_usd":
            baseline = record["baseline"].get(field)
            if baseline is not None and current == Decimal(str(baseline)) and current != Decimal(str(value)):
                changes[field] = value
        elif current == record["baseline"].get(field) and current != value:
            changes[field] = value
    # Append only complete entries. The activity remains the full record on a full card.
    note = f'[{record["source"]}] {record["summary"]}'
    notes = lead.notes or ""
    if (not lead.partial_crm or "notes" in lead.model_fields_set) and note not in notes.splitlines():
        merged = (notes + "\n" if notes else "") + note
        if len(merged) <= 4000:
            changes["notes"] = merged
    return changes


def valid_activity(body):
    if set(body) - {"lead_id", "type", "summary", "due_at"} or "lead_id" not in body:
        return False
    if not isinstance(body.get("summary"), str) or not 1 <= len(body["summary"].strip()) <= 4000:
        return False
    if body.get("type") in {"call_summary", "touchpoint"}:
        return "due_at" not in body
    if body.get("type") == "follow_up_task":
        try:
            return datetime.fromisoformat(body["due_at"]).utcoffset() is not None
        except (KeyError, TypeError, ValueError):
            pass
    return False
