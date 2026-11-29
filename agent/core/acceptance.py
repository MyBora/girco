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


def explicit_yes(text, *, quantity=None):
    answer = normalize(text).replace("’", "'")
    if quantity is not None:
        conflicting_noun = r"\b(?:tickets|biletleri)\b" if quantity == 1 else r"\b(?:ticket|bileti)\b"
        if re.search(conflicting_noun, answer):
            return False
    if answer in ACCEPT:
        return True
    # Whitelist the entire answer: optional price acknowledgement, a first-person
    # purchase decision, and an optional instruction to proceed. No trailing conditions.
    separator = r"[,.! ]+"
    tr = (rf"(?:(?:bu |toplam )?fiyat (?:bana |benim için )?uygun{separator})?"
          rf"(?:evet{separator})?(?:almak istiyorum|satın almak istiyorum|(?:bu )?(?:bileti|biletleri) alıyorum|"
          rf"(?:bu )?siparişi onaylıyorum|(?:lütfen )?(?:bu )?siparişi oluşturun)"
          rf"(?:{separator}(?:devam edelim|işleme devam edin))?")
    en = (rf"(?:(?:that|the|this) price (?:works for me|is fine){separator})?(?:yes{separator})?"
          rf"(?:i (?:want to buy (?:it|the tickets?)|confirm (?:the|this) order)|i'll take (?:it|the tickets?)|"
          rf"(?:please )?(?:go ahead and )?(?:book (?:it|the tickets?)|place (?:the|this) order))"
          rf"(?:{separator}(?:please proceed|go ahead))?")
    return bool(re.fullmatch(tr, answer) or re.fullmatch(en, answer))


def accepts_quote_invitation(text):
    """Assent to receiving a price, only in reply to a question offering a quote."""
    reply = normalize(text).replace("’", "'")
    if asks_ticket_price(text) or reply in SHORT_YES | {
        "yes please", "yes, please", "sure, please do", "yes, send it", "please do",
        "evet lütfen", "evet, lütfen", "olur, gönderin", "evet, gönderebilirsiniz",
    }:
        return True
    reply = reply.rstrip("?").rstrip()
    # A price can be requested as input to a decision the buyer has yet to make.
    price_tr = r"(?:güncel |toplam )?(?:teklifi(?:nizi)?|fiyatı(?:nı)?|tutarı)(?: ve (?:fiyatı|teklifi|toplamı))?"
    send_tr = r"(?:yaz|paylaş|gönder|ilet)"
    price_en = r"(?:the |your |a )?(?:total |current )?(?:price|quote|total|cost)"
    return bool(re.fullmatch(rf"(?:lütfen )?{price_tr} (?:buraya |burada |benimle )?{send_tr}"
                             r"(?:ın|in|ın lütfen|in lütfen|ır mısınız|ir misiniz|abilir misiniz|ebilir misiniz|"
                             r"(?:arsanız|irseniz|ırsanız|erseniz) (?:karar verebilirim|değerlendirebilirim))", reply)
                or re.fullmatch(rf"(?:(?:please|can you|could you) )?(?:post|send|share|give|show|write) (?:me )?"
                                rf"{price_en}(?: here| in this chat)?(?: (?:so (?:that )?i can|to help me) decide)?", reply))


def resolution_candidate(text):
    t = normalize(text).replace("’", "'")
    words = t.split()
    return (3 <= len(words) <= 40 and "?" not in t and not only_wants_information(t)
            and not asks_for_time(t) and not quote_withheld(t)
            and not re.fullmatch(r"(?:çok |çok çok )?teşekkür(?:ler| ederim| ederiz)(?: .?bilgi için)?|"
                                 r"(?:thanks|thank you)(?: (?:so much|very much))?(?: for (?:the |your )?(?:information|help|answer))?", t)
            and not re.search(r"\b(?:ama|ancak|fakat|eğer|belki|henüz|hâlâ|hala|değilim|istemiyorum|giderilmedi|rahatlatmadı|"
                              r"but|however|if|unless|maybe|still|doesn't|didn't|not yet|not interested|not sure)\b", t))


def asks_ticket_price(text):
    """Complete, direct price/discount questions in reply to an existing ticket offer invitation."""
    clauses = [q.strip() for q in re.split(r"[.?!]+", normalize(text).replace("’", "'")) if q.strip()]
    questions = [q for q in clauses if not REPLY_REQUEST.fullmatch(q)]
    forms = (r"(?:bilet(?:in)? )?fiyat[ıi]? (?:ne kadar|kaç(?: (?:dolar|usd))?)|bilet ne kadar|"
             r"(?:bilet(?:in)? )?fiyatını öğrenebilir miyim|(?:bir )?indirim var mı|indirimli fiyat (?:ne kadar|nedir)|"
             r"(?:(?:what(?:'s| is)|(?:can|could) you tell me) (?:the |your )?(?:total |ticket )?price|"
             r"how much (?:is (?:it|the ticket)|(?:does|would) (?:it|the ticket) cost)|"
             r"(?:is there|do you (?:have|offer)) (?:a|any) (?:discount|discounts))")
    return bool(questions) and all(re.fullmatch(forms, q) for q in questions)


def requests_email_details(text):
    if opt_out(text, "whatsapp") or asks_for_time(text):
        return False
    reply = normalize(text).strip(" ?!.")
    return bool(re.fullmatch(r"(?:(?:tabii|evet|olur)[, ]+)?(?:bunu |detayları |ayrıntıları )?"
                             r"e-?posta(?:yla| ile) (?:ayrıntılı (?:bir )?şekilde |detaylı (?:olarak )?)?"
                             r"(?:gönder(?:in|ir misiniz|ebilir misiniz)|paylaş(?:ın|ır mısınız|abilir misiniz))", reply)
                or re.fullmatch(r"(?:(?:yes|sure)[, ]+)?(?:(?:can you|could you|please) )?"
                                r"(?:email me (?:the details|the information)|send (?:me )?(?:this|the details|it) "
                                r"(?:via|by) email)(?: please)?", reply))


def reply_language(text, current):
    """Follow explicit instructions first. Recognize clear requests without guessing from pass names."""
    t = normalize(text)
    choice = permanent_language(text)
    if choice:
        return choice
    if content_language(t):
        return "en" if current.startswith("en") else "tr"
    if requested := requested_reply_language(t):
        return requested
    if LANGUAGE_REFUSAL.search(t):
        return "en" if current.startswith("en") else "tr"
    if re.search(r"(?:^|[.!?]\s*)(?:when (?:is|and where)|where (?:is|will)|what (?:are the event dates|is the (?:ticket )?refund)"
                 r"|which city|has the venue|if i cancel my ticket)\b", t):
        return "en"
    if re.search(r"(?:^|[.!?]\s*)(?:etkinli(?:k|ğin) (?:ne zaman|nerede|hangi|tarihleri)|"
                 r"(?:bilet )?iade (?:politika\w*|koşulları|şartları|edilebilir))\b", t):
        return "tr"
    if re.match(r"^(?:please (?:send|share)|could (?:you|i) |can (?:you|i) |do i |are (?:flights|there) |"
                r"would (?:you|it) |how (?:much|do|can) |is (?:the|there|it) |i(?:'d|’d| would) like )", t):
        return "en"
    if re.match(r"^(?:lütfen (?:gönder|paylaş)|teklif (?:istiyorum|alabilir)|"
                r"(?:bilet|otel|uçak) (?:fiyatı|dahil|ne kadar))", t):
        return "tr"
    return "en" if current.startswith("en") else "tr"


def explicit_quote_request(text):
    """A complete request for a quote, optionally followed by a delivery channel."""
    request = (r"(?:(?:founder|investor|student|community) pass )?teklif(?:ini)? istiyorum|teklif alabilir miyim"
               r"|(?:(?:please|(?:can|could|would) you) )?send (?:me )?a quote|i(?:'d| would) like a quote")
    channel = (r"(?:whatsapp|e-?posta|e-?mail) (?:üzerinden |ile )?gönderin"
               r"|(?:by|via|on) (?:e-?mail|whatsapp)")
    if re.fullmatch(rf"(?:{request})(?:[.!?, ]+(?:{channel}))?[.!?]*", normalize(text)):
        return True
    parts = [p for p in language_clauses(text) if p and not is_language_instruction(p)]
    if len(parts) != 1:
        return False
    lang = r"in (?:english|turkish)"
    route = r"(?:by|via|on) (?:e-?mail|whatsapp)"
    return bool(re.fullmatch(rf"(?:(?:please|can you|could you) )?(?:send|share) (?:me )?(?:the|a) quote "
                             rf"(?:{lang}(?: {route})?|{route}(?: {lang})?)", parts[0])
                or re.fullmatch(r"(?:lütfen )?teklifi (?:ingilizce|türkçe) "
                                r"(?:(?:e-?postayla|e-?maille|e-?posta ile|whatsapp üzerinden) )?"
                                r"(?:gönderin|paylaşın|iletin)", parts[0]))


def quote_withheld(text):
    t = normalize(text).replace("’", "'")
    declined = re.search(
        r"\b(?:don't|do not|never) (?:send|email|give|prepare) (?:me )?(?:(?:a|the|any) )?quote\b|"
        r"\bteklif\w* (?:istiyorum demedim|gönderme(?:yin(?:iz)?)?|istemiyorum)\b", t
    )
    if declined:
        scope = opt_out(t, "voice")
        redirected = (scope == "email" and asks_for_whatsapp(t)) or (scope == "whatsapp" and asks_for_email(t))
        if not redirected:
            return True
    # A condition on buying can follow an unconditional request to see a quote.
    condition = r"\b(?:only if|unless|provided that|şartıyla|koşuluyla|if you (?:guarantee|promise))\b"
    previous_mentions_quote = False
    for clause in re.split(r"[.!?;]+|\b(?:but|ama)\b", t):
        mentions_quote = bool(re.search(r"\b(?:quotes?|teklif\w*)\b", clause))
        if ((mentions_quote and re.search(condition, clause))
                or (previous_mentions_quote and re.match(condition, clause.strip()))):
            return True
        previous_mentions_quote = mentions_quote
    return False


def requires_guarantee(text):
    """A demanded guarantee is a purchase condition; repeating the price cannot resolve it."""
    t = normalize(text)
    return ("?" not in t and bool(re.search(r"\b(?:only if|provided (?:that )?|unless)\b[^.!?]{0,90}\bguarantee\w*\b|"
                                           r"\bgaranti (?:ederseniz|verirseniz|edilirse|şartıyla)\b", t)))


def program_request(text):
    """Identify the requested content even when a separate clause closes a channel."""
    clauses = re.split(r"(?<=[?!])|[,;.]|\b(?:ama|ancak|but|instead)\b", normalize(text).replace("’", "'"))
    allowed = [LANGUAGE_REFUSAL.sub("", part.strip()) for part in clauses if not opt_out(part, "voice")]
    # A refusal of the offer can accompany a positive request for the agenda.
    request = " ".join(part for part in allowed if not (
        re.search(r"\b(?:teklif\w*|quote|offer)\b", part)
        and re.search(r"istemiyorum|don't want|do not want", part)
        and not re.search(r"program|agenda|schedule", part)))
    if (not re.search(r"\b(?:program(?:me|[ıi]\w*)?|agenda|schedule)\b", request)
            or re.search(r"don't|do not|never|gönderme|paylaşma|yollama|istemiyorum", request)
            or not re.search(r"\?|gönder|paylaş|incele|send|share|see the|yes to the|e-?mail (?:me )?the|"
                             r"i(?:'d| would) like (?:the |an? )?(?:agenda|program|schedule)\b", request)):
        return None
    if re.search(r"e-?posta|e-?mail", request):
        return "email"
    return "whatsapp" if "whatsapp" in request else "none"


LANG_NAME = r"(?:ingilizce|türkçe|english|turkish)"
LANGUAGE_REFUSAL = re.compile(
    rf"\b(?:(?:lütfen|please) )?(?:{LANG_NAME}(?: (?:konuşmak|devam etmek))? (?:istemiyorum|olmasın)|"
    rf"(?:do not|don't) (?:want (?:to (?:speak|switch to|continue in) )?|switch to |continue in |speak ){LANG_NAME})"
    r"(?=$|[.,;!?]|\s+(?:but|and|ama|ve)\b)")
SPEECH_REQUEST = re.compile(
    rf"(?:(?:(?:please|let's|can we|could we|i'd like to|i want to) )?"
    rf"(?:switch to|continue in|speak(?: in)?|keep speaking|keep talking in) ({LANG_NAME})"
    rf"|(?:lütfen )?({LANG_NAME}) (?:devam (?:edelim|edebilir miyiz)|konuş(?:alım|abilir miyiz|mak istiyorum)))"
    r"(?: please| lütfen| from now on)?")
REPLY_REQUEST = re.compile(
    rf"(?:(?:please )?(?:reply|answer) in |in )?({LANG_NAME})(?: please| lütfen)?"
    rf"|(?:lütfen )?({LANG_NAME})(?: olarak)? (?:yanıt yazın|cevap yazın|yanıt verin|cevap verin|"
    r"yanıtlayın|cevaplayın|yazın)(?: lütfen)?")


def language_code(word):
    return "en" if word in {"english", "ingilizce"} else "tr"


def language_clauses(text):
    return [part.strip() for part in re.split(r"[,;.?!]|\b(?:but|ama|ancak)\b|"
            r"\b(?:and|ve)\s+(?=(?:please |lütfen )?(?:send|share|continue|switch|teklif|program))",
            normalize(text).replace("’", "'"))]


def is_language_instruction(part):
    return bool(LANGUAGE_REFUSAL.fullmatch(part) or SPEECH_REQUEST.fullmatch(part) or REPLY_REQUEST.fullmatch(part))


def requested_reply_language(text):
    choices = {language_code(m[1] or m[2]) for part in language_clauses(text) if (m := REPLY_REQUEST.fullmatch(part))}
    return choices.pop() if len(choices) == 1 else None


def content_language(text):
    choices = set()
    preceding_document = False
    for part in language_clauses(text):
        if not part:
            continue
        afterthought = re.fullmatch(rf"(?:in )?({LANG_NAME})(?: please| lütfen)?", part)
        if preceding_document and afterthought:
            choices.add(language_code(afterthought[1]))
        preceding_document = False
        if not re.search(r"program|agenda|schedule|teklif|fiyat|quote|e-?posta|e-?mail|whatsapp|"
                         r"send (?:it|this)|share (?:it|this)", part):
            continue
        if re.search(r"\b(?:not|don't|no)\b|istemiyorum|olmasın|gönderme", part):
            continue
        preceding_document = True
        for match in re.finditer(r"\b(?:in|use) (english|turkish)\b|\b(english|turkish) (?:version|copy)\b|"
                                 r"\b(ingilizce|türkçe)\b", part):
            choices.add(language_code(next(word for word in match.groups() if word)))
    return choices.pop() if len(choices) == 1 else None


def permanent_language(text):
    choices = set()
    for part in language_clauses(text):
        if request := SPEECH_REQUEST.fullmatch(part):
            choices.add(language_code(request[1] or request[2]))
    return choices.pop() if len(choices) == 1 else None


def offers_program(text):
    """Recognize a single, direct question offering to send the program in this conversation."""
    return normalize(text).rstrip("?") in {
        "programı göndereyim mi", "programı paylaşayım mı", "etkinlik programını göndereyim mi",
        "shall i send the program", "shall i send you the program", "would you like me to send the agenda",
        "would you like me to send you the program", "would you like the agenda", "shall i send you the agenda",
    }


def asks_for_time(text):
    """Leave the initiative with the buyer when they reserve the next decision."""
    reply = normalize(text).replace("’", "'")
    if re.search(r"\b(?:ben (?:size |sana )?(?:geri )?dönerim|geri dönüş (?:yapacağım|yaparım)|"
                 r"(?:cevabımı|kararımı) (?:ben |kendim )?(?:bildireceğim|ileteceğim)|"
                 r"(?:karar verince|karar verdiğimde) (?:kendim |ben )?(?:yazacağım|döneceğim)|"
                 r"(?:i'll|i will|we'll|we will) (?:get back to you|let you know|contact you|reach out)|"
                 r"(?:şimdi|henüz) karar (?:vermiyorum|vermedim)|(?:i |we )?(?:haven't|have not) decided yet)\b", reply):
        # A buyer may defer the purchase while requesting content right now.
        return not (program_request(text) is not None or asks_for_email(text) or asks_for_whatsapp(text))
    if reply in {"şimdilik değil", "not right now", "not for now"}:
        return True
    return bool(re.fullmatch(
        r"(?:(?:önce|biraz|bir) )?(?:düşüneyim|düşüneceğim|düşünmek istiyorum|düşünmem (?:lazım|gerekiyor)|"
        r"(?:ortağımla|ekibimle) (?:görüşmem|konuşmam) (?:lazım|gerekiyor)|"
        r"(?:ortağıma|ekibime) danış(?:ayım|mam (?:gerek|gerekiyor|lazım)))"
        r"|(?:(?:let me|i'll|i (?:need|want) to) (?:think (?:about it|it over)|"
        r"(?:discuss (?:it|this) with|(?:speak|talk) to|check with) my (?:partner|team))"
        r"|i need (?:some )?time to (?:think|decide))(?: first)?", reply))


def only_wants_information(text):
    reply = normalize(text).replace("’", "'")
    return bool(re.search(
        r"\b(?:sadece|yalnızca|yalnizca)\b[^.!?]{0,85}\b(?:bilmek|öğrenmek|merak|bilgi|soruyorum)\b|"
        r"\b(?:başka sorum yok|satış sorusu sormayın|just answer|just (?:want|need) to know|"
        r"only (?:want to know|asking|need to know)|no follow[- ]?up questions?)\b", reply))


def mentions_matching(text):
    if re.search(r"\b(?:matchmaking|eşleş(?:me|tir)\w*)\b", text):
        return True
    party = re.search(r"\b(?:yatırımcı\w*|investors?|vcs?|venture capitalists?)\b", text)
    meeting = re.search(r"\b(?:görüş\w*|tanış\w*|buluş\w*|randevu\w*|meet(?:ing)?s?|matching|introductions?|"
                        r"appointments?|one[- ]on[- ]one|1[:\-]1|bire ?bir)\b", text)
    return bool(party and meeting)


def mentions_travel(text):
    return any(word in text for word in ("uçak", "uçuş", "otel", "konaklama", "travel", "flight", "hotel", "accommodation"))


def asks_about_coverage(text, topic):
    """Recognize a question about ticket inclusions or meeting access."""
    t = normalize(text)
    if topic == "travel":
        coverage = re.search(r"dahil|kapsa|masraf|ayrıca|ücret|include|cover|cost|pay for", t)
    elif topic == "matching":
        coverage = re.search(r"garanti|kesin|başvur|onay|dahil|mümkün|guarantee|apply|application|approval|include|access", t)
    else:
        return False
    return bool(coverage and ("?" in t or only_wants_information(t)
                or re.search(r"\b(?:m[ıiuü](?:dır|dir|dur|dür)?|(?:is|are|does|can) (?:the|a|an|my|i|it))\b", t)))


def ticket_question_topic(text):
    """Use the subject and coverage question in the same clause to refine generic model labels."""
    topics = set()
    for clause in re.split(r"(?<=[.!?;])|\b(?:if|unless|eğer)\b", normalize(text)):
        if mentions_matching(clause) and asks_about_coverage(clause, "matching"):
            topics.add("matching")
        if mentions_travel(clause) and asks_about_coverage(clause, "travel"):
            topics.add("travel")
    return topics.pop() if len(topics) == 1 else None


def asks_for_email(text):
    t = normalize(text)
    if opt_out(text, "whatsapp") in {"email", "all"}:
        return False
    # A condition on buying need not qualify a preceding request to see the price.
    request = re.split(r"[.!?]\s+(?:i(?:'ll| will| would) (?:only )?buy|"
                       r"ancak .+? satın alırım)\b", t, maxsplit=1)[0]
    if re.search(r"\b(?:only if|unless|provided that|if you|şartıyla|koşuluyla)\b", request):
        return False
    t = request
    if re.match(r"^(?:(?:yes|sure|please)[, ]+)*(?:e-?mail (?:me (?:the |a )?quote|it|the quote))"
                r"(?=$|[.,!]| so (?:that )?i can\b)", t):
        return True
    if explicit_quote_request(t) and "whatsapp" not in t and re.search(r"\be-?(?:mail|posta)", t):
        return True
    return bool(re.search(r"\bteklifi e-?posta(?:dan|yla| üzerinden) (?:incelemek|görmek|almak) (?:isterim|istiyorum)\b|"
                          r"\be-?posta(?:yla| ile|dan| üzerinden)? (?:gönder(?:in|ir misiniz)?|yolla(?:yın)?|yazın)\b|"
                          r"\b(?:send (?:it|the quote|me the quote) (?:by|via) e-?mail|e-?mail me instead)\b", t))


def asks_for_whatsapp(text):
    t = normalize(text)
    if opt_out(t, "whatsapp") in {"whatsapp", "all"}:
        return False
    if explicit_quote_request(t) and "whatsapp" in t and not re.search(r"\be-?(?:mail|posta)", t):
        return True
    return bool(re.search(r"\b(?:sadece|yalnızca|only|just) (?:on |via )?whatsapp\b|\bwhatsapp only\b|"
                          r"\b(?:whatsapp(?:['’]?(?:tan|ta)| üzerinden)?|buradan) (?:gönder|paylaş|yolla)|"
                          r"\bsend (?:it|the quote|me the quote) (?:here|(?:on|via) whatsapp)\b", t))


def whatsapp_only(text):
    return bool(re.search(r"\b(?:sadece|yalnızca|only|just) (?:on |via )?whatsapp\b|\bwhatsapp only\b", normalize(text)))


def opt_out(text, channel):
    t = normalize(text).replace("’", "'")
    # An instruction concerning only a third party does not change this lead's permissions.
    # Keep coordinated objects ("my colleague or me") and any separate withdrawal intact.
    t = re.sub(r"(?:^|(?<=[.!?;]))\s*(?:please )?(?:don't|do not|never|stop)"
               r" (?:contact(?:ing)?|call(?:ing)?|e-?mail(?:ing)?) (?:my|our)"
               r" (?:colleague|assistant|manager|friend|partner|coworker)\s*(?=[.!?;]|$)"
               r"(?![.!?;]\s*(?:(?:and|or|nor) )?(?:me|myself|us|my (?:phone|number|e-?mail))\b)", "", t)
    # Handle qualified list removals first; a general request elsewhere still wins.
    email_list = (r"(?:take me off|remove me from|unsubscribe me from) (?:the|your) (?:e-?mail|mailing) list"
                  r"|remove my e-?mail address from (?:the|your) list"
                  r"|unsubscribe (?:me )?from (?:your |all )?e-?mails\b")
    t, email_removals = re.subn(email_list, "", t)
    scoped_contact = r"\b(?:do not contact|don't contact|stop contacting) me (?:by|via|on|over) "
    t, email_blocks = re.subn(scoped_contact + r"e-?mail\b", "", t)
    t, whatsapp_blocks = re.subn(scoped_contact + r"whatsapp\b", "", t)
    if t in {"bu kadar yeter", "bu kadar yeter, teşekkürler", "that's enough, stop"}:
        return "all"
    if re.search(r"(?:^|[.!?;,])\s*(?:please )?stop(?: please)?\s*(?:$|[.!?;,])|"
                 r"stop contacting|do not contact|don't contact|leave me alone|do not reach out|remove me|take me off (?:the|your) (?:contact )?list|"
                 r"hiçbir kanaldan|iletişim istemiyorum|iletişime geçme|ulaşmayın|"
                 r"\bliste(?:ler)?(?:niz|iniz)?den\s+(?:çıkar|çıkart|sil)|iletişimi kes", t):
        return "all"
    scopes = {"email"} if email_removals or email_blocks else set()
    if whatsapp_blocks:
        scopes.add("whatsapp")
    if re.search(r"aramayın|bir daha arama|(?:^|\bbeni (?:artık )?|\bartık )arama(?=$|[,;.!?]| (?:lütfen|ve|ama)\b)|"
                 r"(?:do not|don't|never|stop) call|no (?:more )?(?:phone )?calls", t):
        scopes.add("voice")
    if re.search(r"(?:e-?posta|e-?mail)(?:ları|larıma|larınızı|larınız|larını|yla|dan|den|le| ile)?"
                 r"(?: (?:artık|bana|bir daha))* (?:(?:gönderme|yazma|atma)(?:y[ıi]n(?:[ıi]z)?)?\b|istemiyorum\b)|"
                 r"(?:do not|don't|never|stop) e-?mail|no (?:more )?e-?mails|"
                 r"(?:stop receiving|(?:no longer|don't|do not) want to receive) (?:any more )?e-?mails\b|"
                 r"(?:e-?posta|e-?mail) almak istemiyorum\b|"
                 r"\b(?:(?:do not|don't|never) send|stop sending) (?:me )?(?:(?:any more|any|more|an) )?e-?mails?\b", t):
        scopes.add("email")
    if re.search(r"whatsapp.{0,18}(?:yazma|gönderme|atma|istemi)|whatsapp(?:'tan|tan| üzerinden) değil|"
                 r"(?:do not|don't|stop|no more) (?:messag\w* (?:me )?(?:on |via )?)?whatsapp", t):
        scopes.add("whatsapp")
    if scopes and re.search(r"\b(?:and|or) (?:call|phone|email|message|text)\b|"
                            r"\b(?:and|or) whatsapp(?: messages?)?(?=$|[.!?,;])|"
                            r"\b(?:ve|veya|ya da) (?:yazma|arama|mesaj atma)", t):
        return "all"
    if scopes:
        return scopes.pop() if len(scopes) == 1 else "all"
    # A transport stop is a place. A separate stop request in the same message still applies.
    contact_text = re.sub(r"\b(?:bus|tram|metro|train|subway) stop\b|\bstop by\b", "", t)
    if re.search(r"unsubscribe|\bstop\b", contact_text):
        return "all"
    if re.search(r"yazmayın|yazma\b|mesaj atma|don't message|do not message", t):
        return channel if channel in {"whatsapp", "email"} else "all"
    return None
