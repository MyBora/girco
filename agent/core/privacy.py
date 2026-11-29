"""Remove payment details from customer-authored text before it reaches storage or a model."""
import re


MASK = "[ödeme bilgisi gizlendi]"
CARD = re.compile(r"(?<!\w)(?:\d[ -]?){12,18}\d(?!\w)")
IBAN = re.compile(r"(?<!\w)[A-Za-z]{2}\d{2}(?:[ -]?[A-Za-z0-9]{4}){2,7}(?:[ -]?[A-Za-z0-9]{1,3})?\b")
LABELED = re.compile(r"(?i)\b(?:cvv2?|cvc2?|t\.?c\.?\s*kimlik(?:\s*(?:no|numara\w*))?|"
                     r"kimlik numara\w*|identity number)\s*[:=#-]?\s*\d{3,11}\b")
TEXT_FIELDS = {"text", "content", "body", "subject", "notes", "summary", "next_action", "key_objection",
               "transcript", "answer", "reply", "question", "program_text", "quantity_text", "primary_goal", "objections"}


def redact(text):
    def iban(match):
        candidate = match.group()
        # Fixed lengths also protect a following word in formats with spaces.
        lengths = {"TR": 26, "DE": 22, "GB": 22, "FR": 27, "NL": 18, "BE": 16, "CH": 21,
                   "AT": 20, "ES": 24, "IT": 27, "IE": 22}
        compact = re.sub(r"[ -]", "", candidate).upper()
        length = lengths.get(compact[:2])
        if length and len(compact) >= length:
            end = [i + 1 for i, c in enumerate(candidate) if c.isalnum()][length - 1]
            return MASK + candidate[end:]
        if 15 <= len(compact) <= 34:
            digits = "".join(str(ord(c) - 55) if c.isalpha() else c for c in compact[4:] + compact[:4])
            if int(digits) % 97 == 1:
                return MASK
        return candidate

    return LABELED.sub(MASK, CARD.sub(MASK, IBAN.sub(iban, text)))


def redact_fields(value, field=None):
    if isinstance(value, dict):
        return {k: redact_fields(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_fields(v, field) for v in value]
    return redact(value) if field in TEXT_FIELDS and isinstance(value, str) else value
