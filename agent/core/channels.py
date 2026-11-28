"""Curated customer-facing facts. Dynamic fields come solely from the current quote."""
from agent.core.models import Quote


def message(act: str, language: str, quote: Quote | None = None):
    en = language.startswith("en")
    phrases = {
        "open": ("Merhaba, Global Connect etkinliğinin yapay zekâ satış asistanıyım. İstanbul'daki etkinliği kısaca konuşabilir miyiz?",
                 "Hi, I'm the AI sales assistant for Global Connect. Is now a good time to discuss the Istanbul event?"),
        "travel": ("Uçak, konaklama ve vize bilete dahil değil. Founder Pass, Startup Showcase ve kurucu oturumlarına erişim sağlıyor. Bu program ilginizi çekiyor mu?",
                   "Flights, accommodation and visa are outside the ticket. Founder Pass includes the Startup Showcase and founder sessions. Does that program interest you?"),
        "matching": ("Yatırımcı eşleştirmesine başvurabilirsiniz. Görüşme kontenjana ve organizatör onayına bağlı. Founder Pass teklifini görmek ister misiniz?",
                     "You can apply for investor matching. Meetings depend on availability and organizer approval. Would you like a Founder Pass quote?"),
        "fit": ("Founder Pass, kurucuları Startup Showcase ve networking alanlarında buluşturuyor. Bu bilet için teklif ister misiniz?",
                "Founder Pass includes the Startup Showcase and founder networking. Would you like a quote for this pass?"),
        "follow": ("Görüşmemizdeki kurucu ve yatırımcılarla tanışma hedefiniz için Founder Pass uygun. Eşleştirme başvurusu kontenjana ve onaya bağlı. Teklifi e-postayla incelemek ister misiniz?",
                   "For the founder and investor networking we discussed, Founder Pass includes the showcase and a matching application. Would you like your quote by email?"),
        "clarify": ("Bu teklifle siparişi şimdi onaylıyor musunuz?", "Do you confirm the order with this quote now?"),
    }
    if act == "offer":
        if quote is None or quote.tier_id != "pass_founder":
            raise ValueError("Founder quote required")
        price = format(quote.final_price_usd, ".2f")
        code = f" ({quote.campaign_code})" if quote.campaign_code else ""
        summary = f"{quote.quantity} × Founder Pass, {price} USD{code}, "
        if en:
            return f"The founder sessions and Startup Showcase fit the networking goal we discussed. {summary}quote {quote.quote_id}. Do you confirm this order?"
        return f"Konuştuğumuz networking hedefiniz için kurucu oturumları ve Startup Showcase bilete dahil. {summary}teklif {quote.quote_id}. Bu siparişi onaylıyor musunuz?"
    return phrases[act][int(en)]
