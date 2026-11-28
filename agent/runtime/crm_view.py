"""Export a self-contained team view from one consistent, read-only SQLite snapshot."""
import argparse
from collections import Counter, defaultdict
from html import escape
import json
from pathlib import Path
import sqlite3
from string import Template

from agent.config import ROOT
from agent.runtime.event_loop import inbound


def status(profile, state, suppressed, initial):
    if state.get("order_id") and state.get("order_state") == "pending_approval":
        return "Sipariş onay bekliyor"
    if state.get("order_id"):
        return "Bu çalıştırmada satış"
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
    if state.get("stage") in {"accept", "wa_reply", "approval"}:
        return "Yanıt veya onay bekliyor"
    if profile["deal_stage"] == "booked":
        return "CRM’de biletli"
    return "Akış sürüyor" if state else "Henüz işlenmedi"


def timeline(db, run):
    history = defaultdict(list)
    for lid, raw, synced in db.execute("SELECT lead,data,synced FROM crm_records WHERE run=? ORDER BY rowid", (run,)):
        rec = json.loads(raw)
        label = {"call_summary": "Görüşme özeti", "touchpoint": "Temas kaydı",
                 "follow_up_task": "Devir görevi"}[rec["type"]]
        if not synced:
            label += " · CRM’e yazılmayı bekliyor"
        summary = rec["summary"]
        if rec.get("due_at"):
            summary += " · Takip zamanı " + rec["due_at"]
        history[lid].append((rec["at"], rec.get("sequence", 0), 1, label, summary))
    for lid, raw in db.execute("SELECT lead,data FROM events WHERE run=? AND kind='message.received' ORDER BY rowid", (run,)):
        event = json.loads(raw)
        msg = inbound(event)
        if msg.get("text"):
            history[lid].append((event.get("occurred_at", ""), event.get("sequence", 0), 0,
                                 "Müşteri · " + str(event.get("channel") or msg.get("channel") or ""), msg["text"]))
    return history


def card(lid, profile, state, blocked, label, events):
    permissions = profile["permissions"]
    allowed = [name for name in ("voice", "whatsapp", "email")
               if permissions[name] and name not in blocked and "all" not in blocked and not permissions["opted_out_all"]]
    quote = state.get("quote") or {}
    entries = "".join(f"<li><b>{escape(kind)}</b> <time>{escape(at)}</time><p>{escape(body)}</p></li>"
                      for at, _, _, kind, body in sorted(events, key=lambda e: e[:3]))
    facts = {"İzinli kanallar": ", ".join(allowed) or "Yok", "CRM aşaması": profile["deal_stage"],
             "Kayıtlı itiraz": profile.get("key_objection"), "Teklif kaydı": quote.get("quote_id"),
             "Teklif tutarı": str(quote["final_price_usd"]) + " USD" if quote else None,
             "Uygunluk başvurusu": state.get("eligibility_id"), "Onay mesajı": state.get("evidence"),
             "Sipariş kaydı": state.get("order_id")}
    fields = "".join(f"<div><dt>{key}</dt><dd>{escape(value)}</dd></div>" for key, value in facts.items() if value)
    return (f'<details data-status="{escape(label)}" data-search="{escape(profile["name"] + " " + lid)}">'
            f'<summary><span><strong>{escape(profile["name"])}</strong><small>{escape(lid)}</small></span>'
            f'<span class="next">{escape(profile.get("next_action") or "Sonraki adım kaydedilmedi")}</span>'
            f'<span class="status">{escape(label)}</span></summary><section><dl>{fields}</dl>'
            f'<h3>Görüşme geçmişi</h3><ol>{entries}</ol>'
            + ("" if entries else "<p>Bu çalıştırmada görüşme kaydı yok.</p>") + "</section></details>")


def render(db, run=None):
    runs = dict((rid, (env, clock)) for rid, env, clock in db.execute("SELECT run,environment,clock FROM crm_runs"))
    if run is None and len(runs) == 1:
        run = next(iter(runs))
    if run not in runs:
        raise ValueError("Çalıştırmayı --run ile seçin. Kayıtlar: " + ", ".join(runs))
    env, clock = runs[run]
    history = timeline(db, run)
    dnc = defaultdict(set)
    for lead, channel in db.execute("SELECT lead,channel FROM dnc WHERE run=?", (run,)):
        dnc[lead].add(channel)
    counts = Counter()
    cards = []
    rows = db.execute("""SELECT p.lead,p.initial_stage,p.data,l.data FROM crm_profiles p
                      LEFT JOIN leads_local l ON l.run=p.run AND l.lead=p.lead WHERE p.run=? ORDER BY p.lead""", (run,))
    for lid, initial, raw, local in rows:
        profile, state = json.loads(raw), json.loads(local or "{}")
        label = status(profile, state, dnc[lid], initial)
        counts[label] += 1
        priority = {"İnsana devir": 0, "Yanıt veya onay bekliyor": 1, "Akış sürüyor": 2}.get(label, 3)
        cards.append((priority, lid, card(lid, profile, state, dnc[lid], label, history[lid])))
    pending, = db.execute("SELECT COUNT(*) FROM crm_records WHERE run=? AND synced=0", (run,)).fetchone()
    html = Template(Path(__file__).with_suffix(".html").read_text(encoding="utf8"))
    return html.substitute(run=escape(run), env=escape(env), clock=escape(clock), sales=counts["Bu çalıştırmada satış"],
                           handoffs=counts["İnsana devir"], pending=pending,
                           options="".join(f"<option>{escape(k)}</option>" for k in sorted(counts)),
                           cards="".join(v for _, _, v in sorted(cards)))


def export(path, output, run=None):
    if output.resolve() == path.resolve() or output.suffix.lower() != ".html":
        raise ValueError("Çıktı için ayrı bir .html dosyası seçin.")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("BEGIN")
        content = render(db, run)
    finally:
        db.close()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / ".runtime/mock.sqlite")
    parser.add_argument("--output", type=Path, default=ROOT / ".runtime/crm.html")
    parser.add_argument("--run")
    args = parser.parse_args()
    try:
        export(args.db, args.output, args.run)
    except (ValueError, sqlite3.Error) as exc:
        parser.exit(1, f"CRM görünümü oluşturulamadı ({exc}).\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
