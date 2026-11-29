"""Published event facts with a bounded TR/EN rendering and explicit question scope."""
from datetime import date
import re

from agent.core.acceptance import normalize


class UnverifiedEventFact(ValueError):
    pass


REFUND_ANSWER = ("Bu demo için örnek kural: Etkinliğe 30 günden fazla süre varsa %80 iade; "
                 "30 gün veya daha az süre kaldığında iade yok. Gerçek etkinlik için geçerli değildir.")


def refund_question(clause):
    """Exclude refund execution, refund status, and a hotel or flight's own policy."""
    return bool(re.fullmatch(
        r"(?:what(?:'s| is) (?:the|your) (?:ticket |event )?(?:refund|cancellation) policy|"
        r"(?:is (?:my|the|this) (?:event )?ticket|are (?:the )?tickets) refundable|"
        r"(?:if i cancel my (?:ticket|order),? (?:how much (?:is refundable|(?:can|would) i get back)|"
        r"(?:can|do|will) i get (?:a refund|my money back)))|"
        r"(?:can|could|would|will) i (?:get (?:my money back|a refund)|have my ticket refunded) "
        r"if (?:i (?:can't|cannot|couldn't) (?:attend|come)|my plans change)|"
        r"(?:(?:o gün )?gelemezsem|planlarım değişirse) (?:bilet iadesi|iade) alabilir miyim|"
        r"(?:bilet(?:in)? )?iade (?:politika(?:sı|nız)|koşulları|şartları) (?:nedir|nelerdir)|"
        r"(?:bilet(?:ler)? )?iade (?:var|edilebilir) mi|"
        r"biletimi iptal edersem(?: ne kadar iade alırım| ne kadarı iade edilir))", clause))


def event_questions(text):
    topics = set()
    for clause in re.split(r"[.?!;]+", normalize(text).replace("’", "'")):
        clause = clause.strip()
        clause = re.sub(r"^(?:(?:can|could|would) you (?:please )?tell me|do you know|i(?:'d| would) like to know) ", "", clause)
        if re.fullmatch(r"(?:when and where|where and when) (?:is|will) the event(?: be(?: held)?)?|"
                        r"etkinlik (?:ne zaman ve nerede|nerede ve ne zaman)(?: yapılacak)?", clause):
            topics.update(("dates", "venue"))
        elif re.fullmatch(r"(?:what are the (?:event dates|dates of the event)|what dates does the event run|"
                          r"when (?:is the event(?: taking place)?|does the event (?:start|end)|the event (?:starts|ends|takes place))|"
                          r"etkinlik (?:ne zaman|hangi tarihlerde)(?: yapılacak)?|etkinliğin tarihleri nedir)", clause):
            topics.add("dates")
        elif re.fullmatch(r"where (?:is the (?:event(?: taking place)?|venue)|will the event (?:be held|take place)|"
                          r"the venue is|the event (?:is taking|takes) place)|which city (?:is hosting|will host) the event|"
                          r"(?:has the (?:exact )?venue been announced|what is the (?:event location|venue address))|"
                          r"etkinlik (?:nerede|hangi şehirde)(?: yapılacak| olacak)?|"
                          r"(?:etkinlik )?mek[âa]nı (?:belli mi|açıklandı mı)", clause):
            topics.add("venue")
        elif refund_question(clause):
            topics.add("refund")
    return tuple(key for key in ("dates", "venue", "refund") if key in topics)


def event_service_review(text):
    for part in re.split(r"(?<=[.?!;])", normalize(text)):
        if ("?" in part and re.search(r"\b(?:venue|event|etkinlik\w*|mek[âa]n\w*)\b", part)
                and re.search(r"\b(?:step[- ]free|wheelchair (?:access|accessible)|childcare|child care|"
                              r"çocuk bakım|tekerlekli sandalye)\b", part)):
            return "Sorulan mekân hizmetini ekip doğrulasın"
        if ("?" in part and re.search(r"refund\w*|iade\w*", part)
                and re.search(r"\b(?:hotel|airline|flight|otel|uçak)\b|"
                              r"\b(?:organizatör|organi[sz]er)\b[^.?!;]{0,60}\b(?:iptal|cancels?)\b", part)):
            return "Sorulan iade durumunun kapsamını ekip doğrulasın"
    return None


def published_facts(event, faq, version):
    facts = {"version": version}
    if not isinstance(event, dict):
        event = {}
    try:
        start, end = (date.fromisoformat(event[key]) for key in ("start_date", "end_date"))
        if start <= end:
            facts["dates"] = {"start": start.isoformat(), "end": end.isoformat()}
    except (KeyError, TypeError, ValueError):
        pass
    location, venue = event.get("location"), event.get("venue")
    if all(isinstance(v, str) and 0 < len(v.strip()) <= 160 and v.isprintable() for v in (location, venue)):
        pending = normalize(venue) in {"mekân daha sonra duyurulacak (demo)", "to be announced", "to be confirmed", "tba", "tbd"}
        facts["venue"] = {"location": location, "venue": None if pending else venue}
    entries = [r.get("a") for r in faq if isinstance(r, dict) and str(r.get("category")).casefold() == "refund"]
    if len(entries) == 1 and isinstance(entries[0], str) and normalize(entries[0]) == normalize(REFUND_ANSWER):
        facts["refund"] = True
    return facts


def event_answer(text, catalog, facts, version):
    topics = event_questions(text)
    if not topics or not facts or facts.get("version") != version or not all(t in facts for t in topics):
        raise UnverifiedEventFact("Missing current event fact")
    lines = []
    for topic in topics:
        if topic == "venue":
            place = facts["venue"]
            lines.append(catalog["venue" if place["venue"] else "venue_pending"].format(**place))
        elif topic == "dates":
            lines.append(catalog["dates"].format(**facts["dates"]))
        else:
            lines.append(catalog["refund"])
    return " ".join(lines)
