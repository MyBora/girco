"""Travel-answer pilot v1. Keep copy, outcome rules and allocation fixed within this pilot."""
from collections import Counter
from math import comb
import re
from secrets import randbelow

from agent.adapters.llm import local
from agent.core.acceptance import normalize

PAIRS = 8
ARMS = {"standard": "Standart yanıt", "example": "Otel örneği"}
PHASES = {"discovery": "Standart yanıttan sonra seyahat konusunun tekrarlanması bekleniyor",
          "pilot": "Karşılaştırma", "waiting": "Eksik yanıt bekleniyor",
          "incomplete": "Eksik gözlem nedeniyle standart yanıt korunuyor", "selected": "Karşılaştırma tamamlandı"}
OUTCOMES = {"quote": "Açık teklif talebi", "repeat": "Seyahat konusu yeniden açıldı",
            "decline": "Ret", "optout": "İletişimden çıkış", "other": "Diğer yanıt",
            "missing": "Görüşme yanıt kaydı olmadan kapandı"}


def hotel_question(text):
    text = normalize(text)
    return bool(re.search(r"\b(?:hotel|otel|konaklama|accommodation)\w*", text)
                and re.search(r"dahil|karşıla|fiyat|ücret|masraf|maliyet|pahalı|bütçe|includ|cover|price|cost|expensive|budget|afford", text))


def outcome(reply, language):
    observed = local(reply, "voice", language)
    if observed.suppression != "none":
        return "optout"
    if observed.intent == "decline":
        return "decline"
    # Count an explicit request in its own clause. Conditional statements and bare assent stay neutral.
    request = (r"(?:(?:founder|investor|student|community) pass )?teklif(?:ini)? istiyorum|teklif alabilir miyim"
               r"|(?:(?:please|could you) )?send (?:me )?a quote|i(?:'d| would) like a quote")
    channel = (r"(?:whatsapp|e-?posta|e-?mail) (?:üzerinden |ile )?gönderin"
               r"|(?:by|via|on) (?:e-?mail|whatsapp)")
    if re.fullmatch(rf"(?:{request})(?:[.!?, ]+(?:{channel}))?[.!?]*", normalize(reply)):
        return "quote"
    return "repeat" if observed.intent == "travel" or hotel_question(reply) else "other"


def next_phase(rows):
    """Rows are in allocation order. Only the prespecified pairs contribute to the decision."""
    pilot = [(arm, result) for phase, arm, result in rows if phase == "pilot"]
    if not pilot and not any(p == "discovery" and r == "repeat" for p, _, r in rows):
        return "discovery", "standard"
    if len(pilot) < 2 * PAIRS:
        if len(pilot) % 2:
            return "pilot", "standard" if pilot[-1][0] == "example" else "example"
        return "pilot", None  # First slot of a new pair is randomly allocated once, inside assign().
    if any(result == "missing" for _, result in pilot):
        return "incomplete", "standard"
    if any(result is None for _, result in pilot):
        return "waiting", "standard"
    wins = losses = 0
    for i in range(0, len(pilot), 2):
        pair = dict(pilot[i:i + 2])
        wins += pair["example"] == "quote" and pair["standard"] != "quote"
        losses += pair["standard"] == "quote" and pair["example"] != "quote"
    discordant = wins + losses
    # Exact one-sided sign test on discordant pairs, evaluated only after the fixed pilot ends.
    p = sum(comb(discordant, n) for n in range(wins, discordant + 1)) / 2 ** discordant
    counts = Counter(pilot)
    guardrails = all(counts["example", r] <= counts["standard", r] for r in ("optout", "decline", "repeat"))
    return "selected", "example" if p <= .05 and guardrails else "standard"


def assign(db, cohort, lead, question):
    run, tier, language, turn = cohort
    with db:
        db.execute("BEGIN IMMEDIATE")
        saved = db.execute("SELECT phase,arm,turn_no,trigger_id FROM travel_trials WHERE run=? AND lead=?",
                           (run, lead)).fetchone()
        if saved:
            return saved[:2] if saved[2:] == (turn, question.get("turn_id")) else None
        rows = db.execute("""SELECT phase,arm,outcome FROM travel_trials
            WHERE run=? AND tier=? AND language=? AND turn_no=? ORDER BY rowid""", cohort).fetchall()
        phase, arm = next_phase(rows)
        arm = arm or ("standard", "example")[randbelow(2)]
        db.execute("""INSERT INTO travel_trials(run,lead,tier,language,turn_no,phase,arm,trigger_id,question)
            VALUES(?,?,?,?,?,?,?,?,?)""", (run, lead, tier, language, turn, phase, arm,
                                           question.get("turn_id"), question["text"][:800]))
        return phase, arm


def finish(db, run, lead, turn, reply, result, *, sent=None, reply_id=None):
    with db:
        db.execute("""UPDATE travel_trials SET reply=?,outcome=?,sent_text=?,reply_id=?
            WHERE run=? AND lead=? AND turn_no=? AND outcome IS NULL""",
                   (reply[:800], result, sent, reply_id, run, lead, turn))
