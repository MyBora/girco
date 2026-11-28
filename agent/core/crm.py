from datetime import datetime

from agent.core.acceptance import normalize


STAGES = ("new", "contacted", "interested", "qualified", "proposal_sent")


def advance_stage(current, requested):
    if current not in STAGES:
        return False
    return requested == "not_interested" or requested in STAGES[STAGES.index(current) + 1:]


def handoff_reason(text):
    text = normalize(text).replace("’", "'")
    if any(phrase in text for phrase in ("istemiyorum", "don't", "do not", "do not want", "never mind")):
        return None
    for phrase in ("bir insanla konuşmak", "bir insanla görüşmek", "temsilciye bağla",
                   "temsilciyle konuşmak", "müşteri temsilcisi istiyorum", "speak to a human",
                   "talk to a human", "talk to a person", "speak to a person", "human agent please"):
        if phrase in text:
            return "Müşteri bir ekip üyesi istedi"
    if any(phrase in text for phrase in ("iade istiyorum", "iptal etmek istiyorum", "cancel my order",
                                         "cancel my ticket", "i want a refund", "refund my order")):
        return "Müşteri iade veya iptal işlemi istedi"
    return None


def card_patch(lead, record):
    changes = {}
    for field, value in record["fields"].items():
        current = getattr(lead, field)
        if field == "deal_stage":
            if advance_stage(current, value):
                changes[field] = value
        elif current == record["baseline"].get(field) and current != value:
            changes[field] = value
    # Append only complete entries. The activity remains the full record on a full card.
    note = f'[{record["source"]}] {record["summary"]}'
    notes = lead.notes or ""
    if note not in notes.splitlines():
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
