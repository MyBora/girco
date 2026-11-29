"""Export a self-contained team view from one consistent, read-only SQLite snapshot."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from html import escape
import json
from pathlib import Path
import sqlite3
from string import Template

from agent.config import ROOT
from agent.core.offers import TICKET_NAMES
from agent.runtime.event_loop import inbound
from agent.runtime import learning


WAITING = {"Yanıt veya onay bekliyor", "Uygunluk kararı bekleniyor", "Sipariş onay bekliyor",
           "Sipariş sonucu araştırılıyor", "Teslim bekleniyor", "Mevcut sipariş onay bekliyor"}
STAGES = {"booked": "Biletli", "contacted": "İletişim kuruldu", "qualified": "Nitelikli müşteri",
          "interested": "İlgileniyor", "not_interested": "İlgilenmiyor", "proposal_sent": "Teklif iletildi",
          "new": "Yeni"}
MONTHS = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()


def instant(raw):
    try:
        stamp = datetime.fromisoformat(raw)
    except (TypeError, ValueError):
        return None
    return stamp if stamp.tzinfo else None


def display_time(raw):
    stamp = instant(raw)
    if stamp is None:
        return raw or ""
    stamp = stamp.astimezone(timezone(timedelta(hours=3)))
    return f"{stamp.day} {MONTHS[stamp.month - 1]} {stamp.year} · {stamp:%H:%M} TSİ"


def status(profile, state, suppressed, initial, missing_receipt=False):
    receipts = state.get("existing_orders", ())
    if len(receipts) > 1 or missing_receipt and profile["deal_stage"] == "booked":
        return "Sipariş kaydı doğrulanmalı"
    if state.get("stage") == "reconcile_order":
        return "Sipariş sonucu araştırılıyor"
    if state.get("recovery_review"):
        return "İnsana devir"
    if state.get("stage") == "program_delivery":
        return "Teslim bekleniyor"
    if state.get("order_id"):
        order_state = state.get("order_state")
        if receipts:
            if receipts[0][0] != state["order_id"]:
                return "Sipariş kaydı doğrulanmalı"
            order_state = receipts[0][1]
        return "Sipariş onay bekliyor" if order_state == "pending_approval" else "Bu çalıştırmada satış"
    if receipts:
        return "Mevcut sipariş onay bekliyor" if receipts[0][1] == "pending_approval" else "Mevcut sipariş"
    if initial == "booked":
        return "Başlangıçta biletli"
    if profile["permissions"]["opted_out_all"] or "all" in suppressed:
        return "İletişim kapalı"
    if state.get("handoff") or (profile.get("next_action") or "").casefold().startswith("human handoff:"):
        return "İnsana devir"
    if state.get("stage") == "stopped" or profile["deal_stage"] == "not_interested":
        return "Takip kapalı"
    if state.get("stage") == "eligibility_wait":
        return "Uygunluk kararı bekleniyor"
    if state.get("stage") in {"accept", "wa_reply", "approval", "budget_choice"}:
        return "Yanıt veya onay bekliyor"
    if profile["deal_stage"] == "booked":
        return "CRM’de biletli"
    return "Akış sürüyor" if state else "Henüz işlenmedi"


def timeline(db, run):
    history = defaultdict(list)
    deadlines = {}
    for lid, raw, synced in db.execute("SELECT lead,data,synced FROM crm_records WHERE run=? ORDER BY rowid", (run,)):
        rec = json.loads(raw)
        label = {"call_summary": "Görüşme özeti", "touchpoint": "Temas kaydı",
                 "follow_up_task": "Devir görevi"}[rec["type"]]
        if not synced:
            label += " · CRM’e yazılmayı bekliyor"
        summary = rec["summary"]
        if rec.get("due_at"):
            summary += " · Takip zamanı " + display_time(rec["due_at"])
            if rec["type"] == "follow_up_task":
                deadlines[lid] = rec["due_at"]
        history[lid].append((rec["at"], rec.get("sequence", 0), 1, label, summary))
    for lid, raw in db.execute("SELECT lead,data FROM events WHERE run=? AND kind='message.received' ORDER BY rowid", (run,)):
        event = json.loads(raw)
        msg = inbound(event)
        if msg.get("text"):
            history[lid].append((event.get("occurred_at", ""), event.get("sequence", 0), 0,
                                 "Müşteri · " + str(event.get("channel") or msg.get("channel") or ""), msg["text"]))
    return history, deadlines


def travel_panel(db, run):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='travel_trials'").fetchone():
        return "", {}, None
    cohorts = defaultdict(list)
    notes = {}
    example = None
    rows = db.execute("""SELECT lead,tier,language,turn_no,phase,arm,question,sent_text,reply,outcome
        FROM travel_trials WHERE run=? ORDER BY rowid""", (run,))
    for lead, tier, lang, turn, phase, arm, question, sent, reply, outcome in rows:
        cohorts[tier, lang, turn].append((phase, arm, outcome))
        if example is None and phase == "pilot" and question and sent and reply:
            example = (lead, question, sent, reply)
        fields = {"Aşama": learning.PHASES[phase], "Atanan yanıt": learning.ARMS[arm], "Müşterinin sorusu": question,
                  "Dayanak": "Etkinlik SSS · Seyahat ve otel dahil mi?",
                  "Gönderilen metin": sent, "Sonraki müşteri sözü": reply,
                  "Gözlenen sonuç": learning.OUTCOMES.get(outcome, "Yanıt kaydı yok")}
        notes[lead] = "<h3>Seyahat itirazı · tur " + str(int(turn)) + '</h3><dl class="facts">' + "".join(
            f"<div><dt>{k}</dt><dd>{escape(v)}</dd></div>" for k, v in fields.items() if v) + "</dl>"
    if not cohorts:
        return "", notes, example
    parts = ['<section id="deney" class="surface experiment"><h2>Seyahat itirazı deneyi</h2>'
             '<p class="sub">Otel giderini örnekle açıklayınca sonraki turda daha çok müşteri teklif istiyor mu?</p>']
    for (tier, lang, turn), trials in sorted(cohorts.items()):
        phase, selected = learning.next_phase(trials)
        decision = "Karar için gözlem toplanıyor" if phase == "pilot" else learning.PHASES[phase]
        if phase == "selected":
            decision += " · Sonraki müşteri için " + learning.ARMS[selected]
            if selected == "standard":
                decision += " · Adayın üstünlük ve olumsuz yanıt koşulları birlikte sağlanmadı."
        pilot = [r for p, _, r in trials if p == "pilot"]
        complete = sum(all(outcome not in {None, "missing"} for outcome in pilot[i:i+2])
                       for i in range(0, len(pilot)-1, 2))
        parts.append(f'<article class="cohort"><h3>{escape(TICKET_NAMES.get(tier, tier))} · {escape(lang.upper())} · Tur {int(turn)}</h3>'
                     f'<p class="decision"><strong>{complete}/{learning.PAIRS} çift tamamlandı</strong> · {escape(decision)}</p>'
                     '<div class="table-scroll" tabindex="0" role="region" aria-label="Yanıt karşılaştırması">'
                     '<table><thead><tr><th scope="col">Yanıt</th><th scope="col">Teklif talebi / yanıt</th>'
                     '<th scope="col">Tekrar soru</th><th scope="col">Ret</th><th scope="col">İletişimden çıkış</th>'
                     '<th scope="col">Eksik yanıt</th></tr></thead><tbody>')
        for arm, name in learning.ARMS.items():
            counts = Counter(r for p, a, r in trials if p == "pilot" and a == arm)
            missing = counts[None] + counts["missing"]
            received = sum(counts.values()) - missing
            ratio = f"{counts['quote']}/{received}" if received else "—"
            parts.append(f'<tr><th scope="row">{name}</th><td>{ratio}</td><td>{counts["repeat"]}</td>'
                         f'<td>{counts["decline"]}</td><td>{counts["optout"]}</td><td>{missing}</td></tr>')
        parts.append("</tbody></table></div>")
        later = Counter(r for p, _, r in trials if p == "selected")
        if later:
            parts.append(f"<p>Karardan sonraki {sum(later.values())} atamada açık teklif talebi {later['quote']}, "
                         f"ret {later['decline']}, iletişimden çıkış {later['optout']}, "
                         f"yanıt kaydı eksik {later[None] + later['missing']}.</p>")
        parts.append("</article>")
    return "".join(parts) + "</section>", notes, example


def followup(profile, state, label):
    if label == "Sipariş kaydı doğrulanmalı":
        if len(state.get("existing_orders", ())) > 1:
            return "Sipariş listesinde birden fazla kayıt veya durum var. Ekip doğrulaması gerekiyor."
        if state.get("order_id") and state.get("existing_orders"):
            return "Yerel sipariş numarası sunucu kaydıyla uyuşmuyor. Ekip doğrulaması gerekiyor."
        return "CRM biletli görünüyor. Bu çalıştırmada eşleşen sipariş bulunamadı. Mevcut kayıt ekipçe doğrulanmalı."
    if label == "Mevcut sipariş":
        return "Sipariş sunucuda doğrulandı."
    if label == "Mevcut sipariş onay bekliyor":
        return "Mevcut siparişin onay sonucu bekleniyor."
    if label == "İletişim kapalı":
        return "İletişim izni kapalı"
    action = profile.get("next_action") or ""
    if label == "İnsana devir":
        reason = state.get("handoff") or action
        return reason.split(":", 1)[-1].strip() or "Ekibin incelemesi bekleniyor"
    if action == "Personalized follow-up":
        if label in {"Takip kapalı", "Başlangıçta biletli", "CRM’de biletli"}:
            return "—"
        return "Kişiye özel takip"
    return action or "Henüz kaydedilmedi"


def card(lid, profile, state, blocked, label, events, trial, deadline):
    permissions = profile["permissions"]
    allowed = [name for name in ("voice", "whatsapp", "email")
               if permissions[name] and name not in blocked and "all" not in blocked and not permissions["opted_out_all"]]
    quote = state.get("quote") or {}
    entries = "".join(f'<li><strong>{escape(kind)}</strong> <time datetime="{escape(at)}">{escape(display_time(at))}</time>'
                      f'<p>{escape(body)}</p></li>' for at, _, _, kind, body in sorted(events, key=lambda e: e[:3], reverse=True))
    channels = {"voice": "Arama", "email": "E-posta", "whatsapp": "WhatsApp"}
    facts = {"İzinli kanallar": ", ".join(channels[n] for n in allowed) or "Yok",
             "CRM aşaması": STAGES.get(profile["deal_stage"], profile["deal_stage"]),
             "Kayıtlı itiraz": profile.get("key_objection"), "Teklif kaydı": quote.get("quote_id"),
             "Teklif tutarı": str(quote["final_price_usd"]) + " USD" if quote else None,
             "Uygunluk başvurusu": state.get("eligibility_id"), "Onay mesajı": state.get("evidence"),
             "Satın alma onay kaydı": state.get("approval_id"), "Rezervasyon kaydı": state.get("hold_id"),
             "Sipariş kaydı": state.get("order_id"), "Program mesajı": (state.get("program_receipt") or {}).get("message_id")}
    if state.get("existing_orders"):
        facts["Sunucudaki sipariş kaydı"] = ", ".join(dict.fromkeys(r[0] for r in state["existing_orders"]))
    if budget := state.get("budget_evidence"):
        facts["Müşterinin toplam bütçesi"] = f'{budget["amount"]} USD · {budget["channel"]} · {budget["source"]}'
    fields = "".join(f"<div><dt>{key}</dt><dd>{escape(value)}</dd></div>" for key, value in facts.items() if value)
    group = ("handoff" if label == "İnsana devir" else "waiting" if label in WAITING
             else "sales" if label == "Bu çalıştırmada satış" else "other")
    return (f'<details id="kayit-{escape(lid)}" data-status="{escape(label)}" data-group="{group}" data-search="{escape(profile["name"] + " " + lid)}">'
            f'<summary><span><strong>{escape(profile["name"])}</strong><small>{escape(lid)}</small></span>'
            f'<span class="status">{escape(label)}</span><span class="next">{escape(followup(profile, state, label))}{deadline}</span>'
            f'</summary><section class="record"><dl class="facts">{fields}</dl>'
            f'{trial}<h3>Görüşme geçmişi</h3><ol class="timeline">{entries}</ol>'
            + ("" if entries else "<p>Bu çalıştırmada görüşme kaydı yok.</p>") + "</section></details>")


def render(db, run=None, *, presentation=False):
    runs = dict((rid, (env, clock)) for rid, env, clock in db.execute("SELECT run,environment,clock FROM crm_runs"))
    if run is None and len(runs) == 1:
        run = next(iter(runs))
    if run not in runs:
        raise ValueError("Çalıştırmayı --run ile seçin. Kayıtlar: " + ", ".join(runs))
    env, clock = runs[run]
    history, deadlines = timeline(db, run)
    snapshot_time = instant(clock)
    panel, trials, example = travel_panel(db, run)
    story = ""
    fallback = None
    dnc = defaultdict(set)
    for lead, channel in db.execute("SELECT lead,channel FROM dnc WHERE run=?", (run,)):
        dnc[lead].add(channel)
    counts = Counter()
    cards = []
    missing = set()
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='booking_discrepancies'").fetchone():
        missing = {r[0] for r in db.execute("SELECT lead FROM booking_discrepancies WHERE run=?", (run,))}
    receipts = defaultdict(list)
    if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='existing_orders'").fetchone():
        for lid, oid, order_state in db.execute(
                "SELECT lead,order_id,state FROM existing_orders WHERE run=? ORDER BY order_id,state", (run,)):
            receipts[lid].append((oid, order_state))
    rows = db.execute("""SELECT p.lead,p.initial_stage,p.data,l.data FROM crm_profiles p
                      LEFT JOIN leads_local l ON l.run=p.run AND l.lead=p.lead WHERE p.run=? ORDER BY p.lead""", (run,))
    for lid, initial, raw, local in rows:
        profile, state = json.loads(raw), json.loads(local or "{}")
        if lid in receipts:
            state["existing_orders"] = receipts[lid]
        label = status(profile, state, dnc[lid], initial, lid in missing)
        counts[label] += 1
        priority = 0 if label == "İnsana devir" else 1 if label in WAITING else 2 if label == "Akış sürüyor" else 3
        due = deadlines.get(lid) if label == "İnsana devir" else None
        due_time = instant(due)
        deadline = ""
        if due_time:
            overdue = snapshot_time and due_time < snapshot_time
            caption = "Takip süresi geçti" if overdue else "Takip zamanı"
            deadline = f'<small class="due">{caption} · <time datetime="{escape(due)}">{escape(display_time(due))}</time></small>'
        cards.append((priority, due_time.timestamp() if due_time else float("inf"), lid,
                      card(lid, profile, state, dnc[lid], label, history[lid], trials.get(lid, ""), deadline)))
        if example and example[0] == lid:
            steps = "".join(f'<div><h3>{title}</h3><p>{escape(value)}</p></div>'
                            for title, value in zip(("Müşteri sordu", "Ajan yanıtladı", "Müşteri karşılık verdi"), example[1:]))
            story = (f'<section class="surface story"><div class="section-head"><div><p class="kicker">İlk yanıtlı pilot kaydı</p>'
                     f'<h2>{escape(profile["name"])} ile görüşme</h2></div><a class="record-link" href="#kayit-{escape(lid)}">'
                     f'Müşteri kaydını aç <span aria-hidden="true">↗</span></a></div><div class="steps">{steps}</div></section>')
        if not example:
            incoming = [e for e in history[lid] if e[2] == 0]
            if incoming:
                last = max(incoming, key=lambda e: e[:3])
                rank = (priority, lid)
                if fallback is None or rank < fallback[0]:
                    fallback = (rank, profile["name"], last[4], label, followup(profile, state, label))
    if not story and fallback:
        (_, lid), name, message, label, action = fallback
        story = (f'<section class="surface story"><div class="section-head"><h2>{escape(name)} ile görüşme</h2>'
                 f'<a class="record-link" href="#kayit-{escape(lid)}">Müşteri kaydını aç ↗</a></div><div class="steps">'
                 f'<div><h3>Son müşteri mesajı</h3><p>{escape(message)}</p></div>'
                 f'<div><h3>Durum</h3><p>{escape(label)}</p></div><div><h3>Sonraki adım</h3><p>{escape(action)}</p></div></div></section>')
    pending, = db.execute("SELECT COUNT(*) FROM crm_records WHERE run=? AND synced=0", (run,)).fetchone()
    html = Template(Path(__file__).with_suffix(".html").read_text(encoding="utf8"))
    env_label = {"mock": "Yerel simülasyon", "dev": "Geliştirme ortamı", "hidden": "Yarışma ortamı"}.get(env, env)
    return html.substitute(run=escape(run), env=escape(env_label), clock=escape(display_time(clock)), sales=counts["Bu çalıştırmada satış"],
                           handoffs=counts["İnsana devir"], pending=pending, travel_panel=panel, story=story,
                           initial_view="sunum" if presentation else "ekip",
                           total=len(cards), waiting=sum(counts[k] for k in WAITING),
                           experiment_link='<a href="#deney">Yanıt deneyi</a>' if panel else "",
                           options="".join(f"<option>{escape(k)}</option>" for k in sorted(counts)
                                           if k not in {"Bu çalıştırmada satış", "İnsana devir"}),
                           cards="".join(v for _, _, _, v in sorted(cards)))


def export(path, output, run=None, *, presentation=False):
    if output.resolve() == path.resolve() or output.suffix.lower() != ".html":
        raise ValueError("Çıktı için ayrı bir .html dosyası seçin.")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("BEGIN")
        content = render(db, run, presentation=presentation)
    finally:
        db.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / ".runtime/mock.sqlite")
    parser.add_argument("--output", type=Path, default=ROOT / ".runtime/crm.html")
    parser.add_argument("--run")
    parser.add_argument("--presentation", action="store_true", help="Sunum görünümü açık bir HTML oluştur.")
    args = parser.parse_args()
    try:
        export(args.db, args.output, args.run, presentation=args.presentation)
    except (ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"CRM görünümü oluşturulamadı ({exc}).\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
