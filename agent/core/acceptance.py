import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("i\u0307", "i")
    return re.sub(r"\s+", " ", text).strip().rstrip(".! ")


# Match complete utterances. "Yes, send an email" is a channel request.
ACCEPT = {"evet", "onaylıyorum", "siparişi onaylıyorum", "evet, onaylıyorum", "tamam, alıyorum", "evet, alıyorum",
          "tamam alalım", "tamam, alalım", "tamam alıyorum",
          "evet, siparişi onaylıyorum", "yes", "i confirm", "yes, i confirm",
          "confirm this order", "i confirm this order", "yes, i confirm this order", "yes, confirm this order", "book it"}
SHORT_YES = {"evet", "yes", "tamam", "olur", "ok", "okay", "sure"}


def explicit_yes(text):
    return normalize(text) in ACCEPT


def program_request(text):
    """Identify the requested content even when a separate clause closes a channel."""
    clauses = re.split(r"[,;.!]|\b(?:ama|ancak|but|instead)\b", normalize(text))
    request = " ".join(part for part in clauses if not opt_out(part, "voice"))
    if (not re.search(r"\b(?:program(?:me|[ıi]\w*)?|agenda|schedule)\b", request)
            or re.search(r"don't|do not|never|gönderme|paylaşma|yollama|istemiyorum", request)
            or not re.search(r"\?|gönder|paylaş|incele|send|share|see the|yes to the|e-?mail (?:me )?the", request)):
        return None
    if re.search(r"e-?posta|e-?mail", request):
        return "email"
    return "whatsapp" if "whatsapp" in request else "none"


def content_language(text):
    t = normalize(text)
    selections = set()
    for part in re.split(r"[,;.!]|\b(?:but|ama)\b", t):
        if re.search(r"\b(?:not|don't|no)\b|istemiyorum|olmasın", part):
            continue
        if re.search(r"\bingilizce\b|\bin english\b", part):
            selections.add("en")
        if re.search(r"\btürkçe\b|\bin turkish\b", part):
            selections.add("tr")
    return selections.pop() if len(selections) == 1 else None


def permanent_language(text):
    t = normalize(text)
    if re.search(r"don't|do not|istemiyorum|olmasın", t):
        return None
    if re.search(r"\b(?:ingilizce|türkçe|english|turkish)\s+(?:devam|konuş)|"
                 r"\b(?:switch to|(?:continue|speak) in) (?:english|turkish)\b", t):
        return "en" if re.search(r"\bingilizce\b|\benglish\b", t) else "tr"
    return None


def offers_program(text):
    """Recognize a single, direct question offering to send the program in this conversation."""
    return normalize(text).rstrip("?") in {
        "programı göndereyim mi", "programı paylaşayım mı", "etkinlik programını göndereyim mi",
        "shall i send the program", "shall i send you the program", "would you like me to send the agenda",
        "would you like me to send you the program", "would you like the agenda", "shall i send you the agenda",
    }


def asks_for_time(text):
    """A stand-alone request for time leaves the current offer unanswered."""
    reply = normalize(text).replace("’", "'")
    if reply in {"şimdilik değil", "not right now", "not for now"}:
        return True
    return bool(re.fullmatch(
        r"(?:(?:önce|biraz|bir) )?(?:düşüneyim|düşüneceğim|düşünmek istiyorum|düşünmem (?:lazım|gerekiyor)|"
        r"(?:ortağımla|ekibimle) (?:görüşmem|konuşmam) (?:lazım|gerekiyor)|"
        r"(?:ortağıma|ekibime) danış(?:ayım|mam (?:gerek|gerekiyor|lazım)))"
        r"|(?:(?:let me|i'll|i (?:need|want) to) (?:think (?:about it|it over)|"
        r"(?:discuss (?:it|this) with|(?:speak|talk) to|check with) my (?:partner|team))"
        r"|i need (?:some )?time to (?:think|decide))(?: first)?", reply))


def asks_for_email(text):
    t = normalize(text)
    if opt_out(text, "whatsapp") in {"email", "all"}:
        return False
    return bool(re.search(r"\be-?posta(?:yla| ile|dan| üzerinden)? (?:gönder(?:in|ir misiniz)?|yolla(?:yın)?|yazın)\b|"
                          r"\b(?:send (?:it|the quote|me the quote) (?:by|via) e-?mail|e-?mail me instead)\b", t))


def asks_for_whatsapp(text):
    t = normalize(text)
    if opt_out(t, "whatsapp") in {"whatsapp", "all"}:
        return False
    return bool(re.search(r"\b(?:sadece|yalnızca|only|just) (?:on |via )?whatsapp\b|\bwhatsapp only\b|"
                          r"\b(?:whatsapp(?:['’]?(?:tan|ta)| üzerinden)?|buradan) (?:gönder|paylaş|yolla)|"
                          r"\bsend (?:it|the quote|me the quote) (?:here|(?:on|via) whatsapp)\b", t))


def whatsapp_only(text):
    return bool(re.search(r"\b(?:sadece|yalnızca|only|just) (?:on |via )?whatsapp\b|\bwhatsapp only\b", normalize(text)))


def opt_out(text, channel):
    t = normalize(text).replace("’", "'")
    if t in {"bu kadar yeter", "bu kadar yeter, teşekkürler", "that's enough, stop"}:
        return "all"
    if re.search(r"stop contacting|do not contact|don't contact|leave me alone|do not reach out|remove me|"
                 r"hiçbir kanaldan|iletişim istemiyorum|iletişime geçme|ulaşmayın|"
                 r"\bliste(?:ler)?(?:niz|iniz)?den\s+(?:çıkar|çıkart|sil)|iletişimi kes", t):
        return "all"
    scopes = set()
    if re.search(r"aramayın|bir daha arama|(?:do not|don't|never|stop) call|no (?:more )?(?:phone )?calls", t):
        scopes.add("voice")
    if re.search(r"(?:e-?posta|e-?mail)(?:yla|dan|den|le| ile)? (?:gönderme|yazma|istemi|atma)|"
                 r"(?:do not|don't|never|stop) e-?mail|no (?:more )?e-?mails", t):
        scopes.add("email")
    if re.search(r"whatsapp.{0,18}(?:yazma|gönderme|atma|istemi)|whatsapp(?:'tan|tan| üzerinden) değil|"
                 r"(?:do not|don't|stop|no more) (?:messag\w* (?:me )?(?:on |via )?)?whatsapp", t):
        scopes.add("whatsapp")
    if scopes and re.search(r"\b(?:and|or) (?:call|email|message|text)\b|\b(?:ve|veya|ya da) (?:yazma|arama|mesaj atma)", t):
        return "all"
    if scopes:
        return scopes.pop() if len(scopes) == 1 else "all"
    if re.search(r"unsubscribe|\bstop\b", t):
        return "all"
    if re.search(r"yazmayın|yazma\b|mesaj atma|don't message|do not message", t):
        return channel if channel in {"whatsapp", "email"} else "all"
    return None
