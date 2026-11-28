import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("i\u0307", "i")
    return re.sub(r"\s+", " ", text).strip().rstrip(".! ")


# Match complete utterances. "Yes, send an email" is a channel request.
ACCEPT = {"evet", "onaylıyorum", "siparişi onaylıyorum", "evet, onaylıyorum",
          "evet, siparişi onaylıyorum", "yes", "i confirm", "yes, i confirm",
          "confirm this order", "i confirm this order", "yes, confirm this order", "book it"}


def explicit_yes(text):
    return normalize(text) in ACCEPT


def opt_out(text, channel):
    t = normalize(text)
    if re.search(r"unsubscribe|stop contacting|do not contact|don't contact|leave me alone|do not reach out|remove me|iletişim istemiyorum|iletişime geçme|ulaşmayın|listeden çıkar|listeden sil|\bstop\b|iletişimi kes", t):
        return "all"
    if re.search(r"aramayın|bir daha arama|do not call|don't call", t):
        return "voice"
    if re.search(r"e-?posta (?:gönderme|istemi)|do not email|don't email", t):
        return "email"
    if re.search(r"yazmayın|yazma\b|mesaj atma|don't message|do not message", t):
        return channel
    return None
