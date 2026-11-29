"""Build the dashboard snapshot from agent state and sandbox reads.

Every value is read from the agent database or the sandbox, or computed with the agent's own
functions (authorize, channel_allowed, explicit_yes, opt_out, current_customer_answer, message).
Where the agent does not record something, the field is None and the UI shows an empty state.
"""

import copy
import json
import re
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from functools import cache
from pathlib import Path

from agent.adapters.sandbox import WRITES
from agent.config import ROOT, Settings
from agent.core.acceptance import asks_for_email, explicit_yes, opt_out
from agent.core.channels import journey_message, templates
from agent.core.compliance import Blocked, Context, authorize, budget_limit, channel_allowed, check_budget, eligibility_state
from agent.core.models import Lead, Quote
from agent.core.offers import REVIEW_TIERS
from agent.runtime.crm_view import STAGES as CRM_STAGE_TR, followup as team_followup, status as team_status
from agent.runtime.event_loop import current_customer_answer, customer_inbound, inbound

SCHEMA = 7  # bump when the snapshot shape changes; the web app ignores cached snapshots of another schema
STAGE_LABEL = {
    "start": "Not contacted yet",
    "voice": "Voice call in progress",
    "end_voice": "Closing the voice call",
    "quote": "Requesting a server quote (or eligibility review)",
    "eligibility_wait": "Waiting for the organizer's eligibility decision",
    "budget_option": "Offering a ticket within the customer's budget",
    "budget_choice": "Waiting for the customer's budget choice",
    "program": "Preparing the requested program",
    "program_delivery": "Sending the requested program",
    "answer_fact": "Answering the customer's written question",
    "whatsapp": "Sending WhatsApp follow-up",
    "wa_reply": "Waiting for WhatsApp reply",
    "wa_close": "Closing WhatsApp, continuing by email",
    "email": "Sending the quote by email",
    "accept": "Waiting for explicit approval",
    "reconfirm": "Asking to clarify the approval",
    "approval": "Recording the customer approval",
    "hold": "Placing a 15-minute seat hold",
    "confirm": "Confirming the order",
    "reconcile_order": "Looking up the order after an uncertain response",
    "crm": "Writing the sale to the CRM",
    "done": "Sale verified",
    "stopped": "Stopped",
}


CRM_ACTIVE_STAGES = {"contacted": "Contacted", "interested": "Interested", "qualified": "Qualified",
                     "proposal_sent": "Proposal sent"}


TEAM_STATUS = {
    "Henüz işlenmedi": ("Not contacted", "new"),
    "Akış sürüyor": ("In conversation", "active"),
    "Yanıt veya onay bekliyor": ("Waiting for the customer", "waiting"),
    "Uygunluk kararı bekleniyor": ("Eligibility review", "waiting"),
    "Teslim bekleniyor": ("Program delivery", "waiting"),
    "Sipariş onay bekliyor": ("Order awaiting approval", "waiting"),
    "Sipariş sonucu araştırılıyor": ("Order lookup after uncertain reply", "waiting"),
    "Bu çalıştırmada satış": ("Won this run", "won"),
    "CRM’de biletli": ("Booked in CRM", "won"),
    "İnsana devir": ("Human handoff", "handoff"),
    "Takip kapalı": ("Closed", "closed"),
    "İletişim kapalı": ("Do not contact", "closed"),
    "Başlangıçta biletli": ("Already booked before this run", "closed"),
}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def dec(value):
    return None if value is None else str(Decimal(str(value)))


def write_action(path: str, method: str) -> str:
    # The sales and booking flows share this endpoint and journal the same message receipt.
    if (method, path) == WRITES["message"]:
        return "message"
    for action, (m, pattern) in WRITES.items():
        head = pattern.split("{")[0]
        if m == method and (path == pattern or (("{" in pattern) and path.startswith(head) and path.endswith(pattern.split("}")[-1]))):
            return action
    return "evaluate" if path == "dev/evaluate" else path


def msg_id(event):
    return event.get("message_id") or (event.get("message") or {}).get("message_id") or (event.get("payload") or {}).get("message_id")


@cache
def template_index():
    """Every approved template in agent/llm/templates, as (key, fixed text fragments around placeholders)."""
    rows = []

    def walk(node, path):
        for key, value in node.items():
            if isinstance(value, dict):
                walk(value, path + (key,))
            elif isinstance(value, str):
                frags = [f.strip() for f in re.split(r"\{[^}]*\}", value) if f.strip()]
                if frags:
                    rows.append((path + (key,), frags))

    for lang in ("tr", "en"):
        walk(templates(lang), ())
    return rows


def _contains(text, frags):
    pos = 0
    for frag in frags:
        found = text.find(frag, pos)
        if found < 0:
            return False
        pos = found + len(frag)
    return True


def detect_act(text):
    """Label an agent message by the approved template it contains. Independent of conversation state,
    so past messages keep their label when the agent's state moves on."""
    if not text:
        return None, []
    best, best_len, recaps = None, 0, set()
    for path, frags in template_index():
        if not _contains(text, frags):
            continue
        key = path[-1]
        if key in {"travel_recap", "matching_recap"}:
            recaps.add(key.removesuffix("_recap"))
            continue
        size = sum(map(len, frags))
        if size > best_len:
            best, best_len = ("open" if path[0] == "market_open" else "program" if key == "program_intro" else key), size
    return best, sorted(recaps)


def hosted_lab_runs():
    """Official Agent Testing Lab results the team transcribed into eval/rounds/hosted-*/rapor.md."""
    out = []
    for path in sorted((ROOT / "eval" / "rounds").glob("hosted-*/rapor.md")):
        text = path.read_text(encoding="utf8")
        rows = re.findall(r"^\|\s*(sc_\d+)\s*\|\s*(.*?)\s*\|\s*(\d+)\s*\|\s*$", text, re.M)
        if not rows:
            continue
        pct = re.search(r"task_success_pct=(\d+)", text)
        label = re.search(r"değerlendirme etiketi `([^`]+)`", text)
        out.append({"file": str(path.relative_to(ROOT)), "round": path.parent.name,
                    "scenarios": [{"id": sid, "name": name, "score": int(score)} for sid, name, score in rows],
                    "passed": sum(1 for _, _, score in rows if int(score) == 100), "total": len(rows),
                    "task_success_pct": int(pct[1]) if pct else None, "label": label[1] if label else None})
    return out


def latest_scores():
    found = []
    for path in sorted((ROOT / "eval" / "rounds").glob("*/scores.json")):
        try:
            found.append({"round": path.parent.name, "file": str(path.relative_to(ROOT)),
                          "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(),
                          "reports": json.loads(path.read_text(encoding="utf8"))})
        except (OSError, ValueError) as exc:
            found.append({"round": path.parent.name, "file": str(path.relative_to(ROOT)), "error": type(exc).__name__})
    return found


# The team's 100-persona rounds, oldest first. Same corpus and format (eval/persona_suite.py).
PERSONA_ROUNDS = (
    ("v1 baseline", "persona-review/baseline.json"),
    ("v2 review fixes", "persona-review/reviewed.json"),
    ("v3 Community Pass", "community-mock/sonuclar.json"),
    ("v4 Student Pass", "student-mock/sonuclar.json"),
    ("v5 site contract", "site-contract/sonuclar.json"),
)


def persona_rounds():
    out = []
    for label, rel in PERSONA_ROUNDS:
        path = ROOT / "eval" / "rounds" / rel
        if path.exists():
            out.append({"label": label, "file": str(path.relative_to(ROOT)),
                        "report": json.loads(path.read_text(encoding="utf8"))})
    return out


def drills(folder: Path):
    out = []
    for path in sorted(folder.glob("*.json")):
        try:
            out.append(json.loads(path.read_text(encoding="utf8")))
        except (OSError, ValueError):
            continue
    return out


def attach_order_evidence(ledger, orders, run, states):
    """Match the order returned by GET /orders to earlier events for that same customer and run."""
    by_order = {(o["lead_id"], o["order_id"]): o for o in orders}
    kinds = {"quote.created": "quote_id", "customer.approval_recorded": "approval_id",
             "ticket_hold.created": "hold_id"}
    prior = {}
    for entry in sorted((e for e in ledger if e["seq"] is not None), key=lambda e: e["seq"]):
        raw = entry["data"]
        if raw.get("run_id") != run or not entry["lead_id"]:
            continue
        fields = {**raw, **(raw.get("payload") or {})}
        lead = entry["lead_id"]
        key = kinds.get(entry["type"])
        if key and fields.get(key):
            prior[(lead, key, fields[key])] = (entry["seq"], fields)
        if entry["type"] not in {"order.confirmed_mock", "order.confirmed", "order.pending_approval"}:
            continue
        order = by_order.get((lead, fields.get("order_id")))
        if not order:
            continue
        links = []
        quoted_amount = None
        for key in kinds.values():
            ref = order.get(key)
            seq, source = prior.get((lead, key, ref), (None, {}))
            matched = seq is not None and seq < entry["seq"]
            status = "matched" if matched else "unavailable"
            if (matched and key != "quote_id" and order.get("quote_id") and source.get("quote_id")
                    and order["quote_id"] != source["quote_id"]):
                status = "conflict"
            if matched and key == "quote_id":
                quoted_amount = source.get("final_price_usd")
            links.append({"field": key, "id": ref, "sequence": seq if matched else None, "status": status})
        ordered_amount = order.get("amount_usd")
        entry["order_evidence"] = {"order_id": order["order_id"], "links": links,
                                   "local_order_match": states.get(lead, {}).get("order_id") == order["order_id"],
                                   "quoted_usd": dec(quoted_amount), "ordered_usd": dec(ordered_amount),
                                   "price_matches": None if quoted_amount is None or ordered_amount is None else
                                   Decimal(str(quoted_amount)) == Decimal(str(ordered_amount))}


class Builder:
    def __init__(self, raw: dict, view, db_path: Path, drills_dir: Path):
        self.raw = raw
        self.view = view
        self.db_path = db_path
        self.drills_dir = drills_dir
        self.run = raw["run"]
        self.agenda = []

    # ------------------------------------------------------------------ sandbox reads
    def sandbox(self):
        v = self.view
        current = v.get("runs/current")
        if (current.get("run_id") or current.get("id")) != self.run:
            raise LookupError("Active sandbox run differs from the agent database run")
        audit = v.pages(f"runs/{self.run}/audit")
        orders = v.pages("orders")
        return current, audit, orders

    def lead_record(self, lead_id):
        try:
            return self.view.get(f"leads/{lead_id}")
        except Exception:
            return None

    def resource(self, group, ident):
        if not ident:
            return None
        try:
            return self.view.get(f"{group}/{ident}")
        except Exception:
            return None

    # ------------------------------------------------------------------ per lead
    def lead_events(self, lead):
        events = [e for e in self.raw["events"] if e.get("lead_id") == lead]
        return sorted(events, key=lambda e: (e.get("sequence") or 0, e["rowid"]))

    def lead_writes(self, lead, state, events):
        sims = {e.get("simulation_id") for e in events if e.get("simulation_id")} | {state.get("session_id")}
        quotes = {(state.get("quote") or {}).get("quote_id")} | {e.get("quote_id") for e in events if e.get("quote_id")}
        holds = {state.get("hold_id")} | {e.get("hold_id") for e in events if e.get("hold_id")}
        sims.discard(None), quotes.discard(None), holds.discard(None)
        rows = []
        for row in self.raw["outbox"]:
            method, path, body = row["request"]
            body = body or {}
            mine = (
                body.get("lead_id") == lead
                or path == f"leads/{lead}"
                or any(path.startswith(f"simulations/{s}/") for s in sims)
                or body.get("quote_id") in quotes
                or any(path == f"ticket-holds/{h}" for h in holds)
            )
            if mine:
                rows.append({**row, "method": method, "path": path, "body": body,
                             "action": write_action(path, method), "dispatched": row["key"] in self.raw["dispatched"]})
        return rows

    def journey(self, lead, state, events, writes, quote):
        items = []
        by_sim_start = {w["response"]["simulation_id"]: w for w in writes
                        if w["action"] == "start" and w["response"] and w["response"].get("simulation_id")}
        turns_by_sim = {}
        for w in writes:
            if w["action"] == "turn":
                turns_by_sim.setdefault(w["path"].split("/")[1], []).append(w)
        sent = {w["response"]["message_id"]: w for w in writes
                if w["action"] == "message" and w["response"] and w["response"].get("message_id")}
        turn_events = {}
        status = {}
        for e in events:
            kind = e.get("event_type")
            if kind == "simulation.turn":
                turn_events.setdefault(e.get("simulation_id"), []).append(e)
            elif kind in {"message.delivered", "message.failed"}:
                status[msg_id(e)] = kind.split(".")[1]
        for e in events:
            kind, seq, at = e.get("event_type"), e.get("sequence"), e.get("occurred_at")
            if kind == "simulation.started":
                w = by_sim_start.get(e.get("simulation_id"))
                greeting = ((w or {}).get("response") or {}).get("next", {}).get("text")
                items.append({"seq": seq, "sub": 0, "kind": "system", "channel": "voice", "at": at,
                              "text": "Voice call started (AI-to-AI, text)", "ref": e.get("simulation_id")})
                if greeting:
                    items.append({"seq": seq, "sub": 1, "kind": "customer", "channel": "voice", "at": at,
                                  "text": greeting, "ref": (w["response"]["next"] or {}).get("turn_id")})
            elif kind == "simulation.turn":
                sim = e.get("simulation_id")
                index = turn_events[sim].index(e)
                w = (turns_by_sim.get(sim) or [None] * (index + 1))[index] if index < len(turns_by_sim.get(sim, [])) else None
                if w:
                    act, recap = detect_act(w["body"].get("text", ""))
                    items.append({"seq": seq, "sub": 0, "kind": "agent", "channel": "voice", "at": at,
                                  "text": w["body"].get("text"), "act": act, "recap": recap, "ref": e.get("event_id")})
                    reply = ((w["response"] or {}).get("next") or {})
                    if reply.get("text"):
                        items.append({"seq": seq, "sub": 1, "kind": "customer", "channel": "voice", "at": at,
                                      "text": reply["text"], "ref": reply.get("turn_id")})
            elif kind == "simulation.completed":
                items.append({"seq": seq, "sub": 0, "kind": "system", "channel": "voice", "at": at,
                              "text": "Voice call ended", "ref": e.get("simulation_id")})
            elif kind == "message.queued":
                mid = msg_id(e)
                w = sent.get(mid)
                text = w["body"].get("text") if w else None
                act, recap = detect_act(text or "")
                items.append({"seq": seq, "sub": 0, "kind": "agent", "channel": e.get("channel"), "at": at,
                              "text": text, "act": act, "recap": recap, "ref": mid,
                              "status": status.get(mid, "queued"), "subject": (w or {}).get("body", {}).get("subject")})
            elif kind in {"eligibility.approved", "eligibility.rejected"}:
                row = e.get("payload") or e
                items.append({"seq": seq, "sub": 0, "kind": "system", "channel": None, "at": at,
                              "text": f"Organizer {kind.split('.')[1]} eligibility for {row.get('tier_id', 'the ticket')}",
                              "ref": e.get("event_id")})
            elif kind == "message.received":
                m = inbound(e)
                if not m:
                    continue
                items.append({"seq": seq, "sub": 0, "kind": "customer" if customer_inbound(e) else "noncustomer",
                              "channel": e.get("channel"), "at": at, "text": m.get("text"), "ref": m.get("message_id"),
                              "in_reply_to": m.get("in_reply_to") or e.get("in_reply_to")})
        items.sort(key=lambda i: (i["seq"] or 0, i["sub"]))
        return items

    def context(self, lead_rec, state, current, agenda):
        try:
            lead = Lead.model_validate(lead_rec)
        except Exception:
            return None
        quote = Quote.model_validate(state["quote"]) if state.get("quote") else None
        return Context(lead, current.get("kind"), datetime.fromisoformat(current["clock"]["now"]),
                       current.get("business_version"), copy.deepcopy(state), quote,
                       dev_helper=self.view.environment == "mock" or (current.get("kind") == "dev" and Settings.load().dev_helper),
                       expected_kind=current.get("kind"), agenda=agenda)

    def candidates(self, ctx, state, lead_id):
        """Dry-run the agent's own write gate (core.compliance.authorize) for each candidate action.
        Outgoing text is rendered with the agent's own journey_message, exactly as the gate expects."""
        if ctx is None:
            return None
        s = ctx.state
        lang = s.get("language", "tr")

        def check(action, body, act=None, **overrides):
            trial = copy.copy(ctx)
            trial.state = {**copy.deepcopy(s), **overrides, **({"act": act} if act else {})}
            try:
                if act:
                    body = {**body, "text": journey_message(act, trial.state, ctx.quote, agenda=ctx.agenda,
                                                            business_version=ctx.version)}
                authorize(action, body, trial)
                return {"allowed": True, "rule": None}
            except Blocked as exc:
                return {"allowed": False, "rule": str(exc)}
            except (ValueError, KeyError, TypeError) as exc:
                return {"allowed": False, "rule": f"not applicable ({type(exc).__name__}: {exc})"}

        tier = ctx.lead.interested_tier
        out = [{"id": "ask", "label": "Ask a question (voice turn)", **check("turn", {}, act="fit")}]
        if tier in REVIEW_TIERS:
            out.append({"id": "eligibility", "label": "Request eligibility review",
                        **check("eligibility", {"lead_id": lead_id, "tier_id": tier}, tier=tier)})
        out.append({"id": "quote", "label": "Request a server quote",
                    **check("quote", {"lead_id": lead_id, "tier_id": tier, "quantity": s.get("quantity", 1),
                                      **({"campaign_code": s["campaign"]} if s.get("campaign") else {})}, tier=tier)})
        for channel, act, label in (("whatsapp", "follow", "Follow up on WhatsApp"),
                                    ("email", "offer", "Send the quote by email")):
            body = {"lead_id": lead_id, "channel": channel}
            if channel in s.get("threads", {}):
                body["thread_id"] = s["threads"][channel]
            if channel == "email":
                body["subject"] = "Your Istanbul event quote" if lang.startswith("en") else "İstanbul etkinliği teklifiniz"
            if act == "offer" and not ctx.quote:
                out.append({"id": channel, "label": label, "allowed": False, "rule": "No server quote to send yet"})
            else:
                out.append({"id": channel, "label": label, **check("message", body, act=act)})
        if ctx.quote:
            out.append({"id": "approval", "label": "Record the customer approval",
                        **check("approval", {"lead_id": lead_id, "quote_id": ctx.quote.quote_id})})
            out.append({"id": "hold", "label": "Place the 15-minute seat hold",
                        **check("hold", {"quote_id": ctx.quote.quote_id})})
            out.append({"id": "confirm", "label": "Confirm the order",
                        **check("confirm", {"quote_id": ctx.quote.quote_id, "hold_id": s.get("hold_id"),
                                            "approval_id": s.get("approval_id")})})
        else:
            for cid, label in (("approval", "Record the customer approval"), ("hold", "Place the 15-minute seat hold"),
                               ("confirm", "Confirm the order")):
                out.append({"id": cid, "label": label, "allowed": False, "rule": "No server quote"})
        if s.get("handoff"):
            hand = {"allowed": False, "rule": "A human handoff is already open"}
        elif s.get("order_id"):
            hand = {"allowed": False, "rule": "Order exists; sale complete"}
        elif "all" in s.get("dnc", []):
            hand = {"allowed": False, "rule": "All contact suppressed"}
        else:
            hand = {"allowed": True, "rule": None, "note": "opened only when the customer asks for a person or a refund"}
        out.append({"id": "handoff", "label": "Hand off to a human", **hand, "source": "Journey.handoff"})
        out.append({"id": "wait", "label": "Wait for the customer", "allowed": True, "rule": None})
        return out

    def selected(self, state):
        stage = state.get("stage", "start")
        review = state.get("tier") in REVIEW_TIERS
        mapping = {
            "start": "ask", "voice": "ask", "end_voice": "quote",
            "quote": "eligibility" if review and not state.get("eligibility_id") else "quote",
            "eligibility_wait": "wait", "budget_choice": "wait", "whatsapp": "whatsapp",
            "wa_reply": "wait", "email": "email", "accept": "wait", "reconfirm": "email",
            "approval": "approval", "hold": "hold", "confirm": "confirm",
        }
        if state.get("handoff"):
            return "handoff", f"Handoff: {state['handoff']}"
        if stage in {"done", "crm"}:
            return None, "Sale verified; no further sales action"
        if stage == "stopped":
            return None, f"Stopped: {state.get('terminal') or 'no reason recorded'}"
        # Stages without a single candidate row (program, written answer, budget option, order lookup, WhatsApp close).
        return mapping.get(stage), STAGE_LABEL.get(stage, stage)

    def lead_view(self, lead_id, state, current, audit, orders):
        events = self.lead_events(lead_id)
        writes = self.lead_writes(lead_id, state, events)
        lead_rec = self.lead_record(lead_id) or {}
        profile = self.raw["profiles"].get(lead_id, {})
        quote = Quote.model_validate(state["quote"]) if state.get("quote") else None
        journey = self.journey(lead_id, state, events, writes, quote)
        seq_of = {i["ref"]: i["seq"] for i in journey if i.get("ref")}
        ctx = self.context(lead_rec, state, current, self.agenda) if lead_rec else None
        try:
            lead_model = Lead.model_validate(lead_rec) if lead_rec else None
        except Exception:
            lead_model = None
        limit = budget_limit(lead_model, state) if lead_model else None
        declared = state.get("budget_evidence") or None
        asked_budget = any(i["kind"] == "agent" and i.get("act") == "budget_question" for i in journey)

        # ---------- known facts ----------
        details = lead_rec.get("details") or state.get("known") or {}
        customer_turns = [i for i in journey if i["kind"] == "customer"]
        topic_source = {}
        for idx, item in enumerate(journey):
            if item["kind"] == "agent" and item.get("act") in {"travel", "matching"}:
                prior = [c for c in journey[:idx] if c["kind"] == "customer" and c["channel"] == "voice"]
                if prior and item["act"] not in topic_source:
                    topic_source[item["act"]] = {"raised_seq": prior[-1]["seq"], "raised_text": prior[-1]["text"],
                                                 "answered_seq": item["seq"]}
        recaps = [{"topic": t, "seq": i["seq"], "channel": i["channel"]}
                  for i in journey if i["kind"] == "agent" and i["channel"] != "voice" for t in i.get("recap", [])]
        optouts = []
        for c in customer_turns:
            scope = opt_out(c["text"] or "", c["channel"] or "voice")
            if scope:
                optouts.append({"scope": scope, "seq": c["seq"], "channel": c["channel"], "text": c["text"]})
        switches = [{"seq": c["seq"], "channel": c["channel"], "text": c["text"]}
                    for c in customer_turns if c["channel"] == "whatsapp" and asks_for_email(c["text"] or "")]
        suppressed = sorted({r["channel"] for r in self.raw["dnc"] if r["lead"] == lead_id} | set(state.get("dnc", [])))
        perms = lead_rec.get("permissions") or profile.get("permissions") or {}
        voice_started = next((i["seq"] for i in journey if i["kind"] == "system" and i["channel"] == "voice"), None)
        approval_seq = seq_of.get(state.get("evidence"))
        facts = {
            "source_note": "CRM = the sandbox lead record. The agent's templates contain no role or goal question.",
            "budget": ({"usd": dec(limit), "crm_usd": dec(lead_rec.get("budget_usd")),
                        "declared_usd": dec(declared["amount"]) if declared else None,
                        "declared_seq": declared.get("sequence") if declared else None,
                        "source": "customer" if declared and Decimal(declared["amount"]) == limit else "crm",
                        "asked": asked_budget,
                        "used_by": "check_budget: the lower of CRM and customer-stated budget, before every offer and checkout step"}
                       if limit is not None else None),
            "role": {"value": details.get("role"), "source": "crm"} if details.get("role") else None,
            "startup": details.get("startup"),
            "goal": {"value": details.get("primary_goal"), "source": "crm"} if details.get("primary_goal") else None,
            "segment": lead_rec.get("segment"),
            "interested_tier": lead_rec.get("interested_tier"),
            "crm_objections": details.get("objections") or [],
            "key_objection": lead_rec.get("key_objection") or profile.get("key_objection"),
            "discussed": [{"topic": t, **topic_source.get(t, {})} for t in state.get("discussed", [])],
            "recaps": recaps,
            "language": {"crm": lead_rec.get("preferred_language"), "conversation": state.get("language"),
                         "voice_seq": voice_started},
            "consents": {"crm": perms, "suppressed": suppressed, "optouts": optouts, "switches": switches,
                         "active": [c for c in ("voice", "whatsapp", "email") if ctx and channel_allowed(ctx, c)] if ctx else None},
            "approval": {"text": state.get("answer"), "seq": approval_seq, "message_id": state.get("evidence"),
                         "explicit_yes": explicit_yes(state.get("answer") or "")} if state.get("answer") else None,
        }

        # ---------- blockers ----------
        over = None
        if quote and lead_model and limit is not None:
            try:
                check_budget(quote, lead_model, state)
                over = False
            except Blocked:
                over = True
        blockers = [
            {"id": "price", "label": "Ticket price", "tracked": True,
             "status": "blocking" if over or state.get("terminal") == "over budget" else ("cleared" if over is False else "unchecked"),
             "detail": (f"quote {dec(quote.final_price_usd)} USD vs budget {dec(limit)} USD (check_budget)"
                        if quote and limit is not None else "checked when a quote exists")},
            {"id": "travel", "label": "Total trip cost", "tracked": True,
             "status": "addressed" if "travel" in state.get("discussed", []) else "not raised",
             "source": topic_source.get("travel"), "recap": [r for r in recaps if r["topic"] == "travel"]},
            {"id": "matching", "label": "Unclear value: investor meeting not guaranteed", "tracked": True,
             "status": "addressed" if "matching" in state.get("discussed", []) else "not raised",
             "source": topic_source.get("matching"), "recap": [r for r in recaps if r["topic"] == "matching"]},
            {"id": "time", "label": "Time / schedule", "tracked": False, "status": "not tracked"},
            {"id": "decline", "label": "Not interested", "tracked": True,
             "status": "blocking" if state.get("terminal") in {"declined", "voice declined"}
             or lead_rec.get("deal_stage") == "not_interested" else "no decline detected"},
        ]
        if state.get("open_issue"):
            blockers.append({"id": "open_issue", "label": "Open issue after the call", "tracked": True, "status": "blocking",
                             "detail": "voice call ended without an offer request"})

        # ---------- decision ----------
        sel, reason = self.selected(state)
        path = [{"stage": d["action"], "label": STAGE_LABEL.get(d["action"], d["action"]),
                 "evidence": d["evidence"] or None, "evidence_seq": seq_of.get(d["evidence"])}
                for d in self.raw["decisions"] if d["lead"] == lead_id]
        executed = [{"action": w["action"], "method": w["method"], "path": w["path"], "dispatched": w["dispatched"],
                     "answered": w["response"] is not None, "key": w["key"]} for w in writes]

        # ---------- execution ----------
        lead_orders = [o for o in orders if o.get("lead_id") == lead_id and o.get("state") != "cancelled"]
        order = next((o for o in lead_orders if o.get("order_id") == state.get("order_id")), None) or (lead_orders[0] if lead_orders else None)
        q_rec = self.resource("quotes", quote.quote_id) if quote else None
        hold = self.resource("ticket-holds", state.get("hold_id")) if state.get("hold_id") else None
        approval_write = next((w for w in writes if w["action"] == "approval" and quote and w["body"].get("quote_id") == quote.quote_id), None)
        confirm_write = next((w for w in writes if w["action"] == "confirm" and w["body"].get("hold_id") == state.get("hold_id")), None)
        crm_sale = next((r for r in self.raw["crm_records"] if r["lead"] == lead_id and r["source"] == state.get("order_id")), None)
        lead_audit = [a for a in audit if a.get("lead_id") == lead_id]
        history = events
        approval_current = (bool(state.get("evidence")) and
                            current_customer_answer(history, state.get("evidence"), state.get("email") or {}))
        seq_kind = lambda kind, field=None, value=None: next(  # noqa: E731
            (e.get("sequence") for e in events if e.get("event_type") == kind and (field is None or e.get(field) == value)), None)
        tier = state.get("tier") or lead_rec.get("interested_tier")
        elig_row = state.get("eligibility") or {}
        elig_event = next((e for e in reversed(events) if e.get("event_type") in {"eligibility.approved", "eligibility.rejected"}), None)
        execution = {
            "eligibility": ({"required": True, "tier_id": tier, "request_id": state.get("eligibility_id"),
                             "state": (eligibility_state(ctx) if ctx else None) or elig_row.get("state"),
                             "seq": elig_event.get("sequence") if elig_event else None} if tier in REVIEW_TIERS else None),
            "consent": {"email_allowed": channel_allowed(ctx, "email") if ctx else None,
                        "audit_for_lead": len(lead_audit), "suppressed": suppressed},
            "quote": ({**(q_rec or {}), **state["quote"], "seq": seq_kind("quote.created", "quote_id", quote.quote_id),
                       "within_budget": over is False} if quote else None),
            "hold": ({**(hold or {}), "hold_id": state.get("hold_id"), "expires_at": (hold or {}).get("expires_at") or state.get("hold_expires"),
                      "seq": seq_kind("ticket_hold.created", "hold_id", state.get("hold_id"))} if state.get("hold_id") else None),
            "approval": ({"text": state.get("answer"), "seq": approval_seq, "message_id": state.get("evidence"),
                          "approval_id": state.get("approval_id"), "explicit_yes": explicit_yes(state.get("answer") or ""),
                          "current_answer": approval_current,
                          "source": "dev_helper" if approval_write else ("sandbox event" if state.get("approval_id") else None)}
                         if state.get("answer") else None),
            "order": ({**order, "seq": seq_kind("order.confirmed_mock", "order_id", order.get("order_id"))} if order else None),
            "reconciling": state.get("stage") == "reconcile_order",
            "crm": {"record_synced": crm_sale["synced"] if crm_sale else None, "deal_stage": lead_rec.get("deal_stage"),
                    "next_action": lead_rec.get("next_action"),
                    "pending_records": sum(1 for r in self.raw["crm_records"] if r["lead"] == lead_id and not r["synced"])},
            "idempotency": ({"key": confirm_write["key"], "dispatched": confirm_write["dispatched"],
                             "answered": confirm_write["response"] is not None} if confirm_write else None),
        }
        proof = None
        if order:
            quote_matches = None
            if quote and order.get("quote_id") and order.get("amount_usd") is not None:
                quote_matches = (order["quote_id"] == quote.quote_id and order.get("tier_id") == quote.tier_id
                                 and order.get("quantity") == quote.quantity
                                 and Decimal(str(order["amount_usd"])) == quote.final_price_usd)
            checks = {
                "order_matches_quote": quote_matches,
                "order_matches_hold": (order["hold_id"] == state["hold_id"]
                                       if order.get("hold_id") and state.get("hold_id") else None),
                "one_order_for_customer": len(lead_orders) == 1,
                "within_crm_budget": over is False,
                "explicit_unconditional_yes": explicit_yes(state.get("answer") or ""),
                "approval_is_latest_customer_answer": bool(approval_current),
                "no_blocked_contact_attempts": not lead_audit,
                # None = written by the agent but not yet sent to the CRM (pending), False = never written.
                "crm_sale_synced": True if crm_sale and crm_sale["synced"] else (None if crm_sale or state.get("stage") in {"confirm", "crm"} else False),
                "payment_not_charged": order.get("payment_status") == "not_charged",
                # Student/Investor orders wait for the organizer: pending, not failed.
                "order_confirmed_by_server": True if order.get("state") == "confirmed_mock" else (
                    None if order.get("state") == "pending_approval" else False),
            }
            pending_reasons = [label for key, label in (("crm_sale_synced", "CRM sync"),
                                                        ("order_confirmed_by_server", "organizer approval"))
                               if checks[key] is None]
            proof = {
                "order_id": order.get("order_id"), "state": order.get("state"), "tier_id": order.get("tier_id"),
                "quantity": order.get("quantity"), "amount_usd": dec(order.get("amount_usd")),
                "base_price_usd": dec((q_rec or {}).get("base_price_usd")), "discount_usd": dec((q_rec or {}).get("discount_usd")),
                "campaign_code": (quote.campaign_code if quote else None), "quote_id": quote.quote_id if quote else None,
                "approval_id": state.get("approval_id"), "approval_message_id": state.get("evidence"),
                "approval_source": execution["approval"]["source"] if execution["approval"] else None,
                "linked_seqs": sorted(s for s in {seq_kind("quote.created", "quote_id", quote.quote_id if quote else None),
                                                  approval_seq, execution["hold"]["seq"] if execution["hold"] else None,
                                                  execution["order"]["seq"]} if s),
                "checks": checks, "verified": all(v is True for v in checks.values()),
                "pending": bool(pending_reasons) and not any(v is False for v in checks.values()),
                "pending_reasons": pending_reasons,
            }

        stage_label = STAGE_LABEL.get(state.get("stage"), state.get("stage"))
        if proof and not proof["verified"] and state.get("stage") == "done":
            stage_label = "Order recorded · review required"
        if order and order.get("state") == "pending_approval" and state.get("stage") in {"done", "crm"}:
            # A Student/Investor order is placed but not yet confirmed by the organizer: do not call it verified.
            stage_label = reason = "Order placed; awaiting the organizer's approval"
        return {
            "lead_id": lead_id, "name": lead_rec.get("name") or profile.get("name"), "stage": state.get("stage"),
            "stage_label": stage_label, "terminal": state.get("terminal"),
            "handoff": state.get("handoff"), "deal_stage": lead_rec.get("deal_stage"),
            "journey": journey, "facts": facts, "blockers": blockers,
            "decision": {"selected": sel, "reason": reason, "candidates": self.candidates(ctx, state, lead_id),
                         "path": path, "executed": executed,
                         "evaluated_at": current["clock"]["now"]},
            "execution": execution, "proof": proof,
        }

    def crm(self, orders, feed):
        """One CRM row per customer, with the team's own status labels (agent/runtime/crm_view)."""
        raw = self.raw
        records = {r["id"]: r for r in self.view.pages("leads")}
        current = self.view.get(f"runs/{self.run}/state")
        if (current["run"].get("run_id") or current["run"].get("id")) != self.run:
            raise LookupError("CRM state belongs to another run")
        live = {r["lead_id"]: r for r in current["leads"]}
        # State lists the most recent quotes first. Match the order's exact quote when available.
        quote_rows = current["quotes"]["items"]
        quotes = {q["lead_id"]: q for q in reversed(quote_rows)}
        quote_by_id = {q["quote_id"]: q for q in quote_rows}
        eligible = {}
        for request in sorted(self.view.pages("eligibility-requests"), key=lambda r: r.get("created_at") or ""):
            if request.get("kind") == "eligibility":
                eligible[(request["lead_id"], request.get("tier_id"))] = request["state"]
        active_orders = [o for o in orders if o.get("state") in {"confirmed_mock", "pending_approval"}]
        by_customer = {}
        for order in sorted(active_orders, key=lambda o: (o["state"] == "confirmed_mock", o.get("created_at") or "")):
            by_customer[order["lead_id"]] = order
        contact = {e.get("lead_id") for e in feed if e.get("event_type") in {"simulation.started", "message.queued"}}
        suppressed = {}
        for r in raw["dnc"]:
            suppressed.setdefault(r["lead"], set()).add(r["channel"])
        last_seq = {}
        for e in feed:
            if e.get("lead_id"):
                last_seq[e["lead_id"]] = max(last_seq.get(e["lead_id"], 0), e.get("sequence") or 0)
        activity = {}
        for rec in raw["crm_records"]:
            activity.setdefault(rec["lead"], []).append(
                {"type": rec.get("type"), "summary": rec.get("summary"), "at": rec.get("at"), "due_at": rec.get("due_at"),
                 "synced": rec["synced"], "sequence": rec.get("sequence"), "source": rec.get("source")})
        rows, tasks = [], []
        for lid, rec in sorted(records.items()):
            profile = {**raw["profiles"].get(lid, {}), **rec, **live.get(lid, {})}
            # Only current run-state permissions authorize the displayed channels.
            profile["permissions"] = live.get(lid, {}).get("permissions") or {}

            state = raw["states"].get(lid, {})
            order = by_customer.get(lid)
            st = dict(state)
            if order:
                st.update(order_id=order["order_id"], order_state=order["state"])
            else:
                st.pop("order_id", None)
            perms = profile.get("permissions") or {}
            blocked = suppressed.get(lid, set()) | set(state.get("dnc", []))
            try:
                label_tr = team_status(profile, st, blocked, profile.get("initial_stage"))
                next_step = team_followup(profile, st, label_tr)
            except (KeyError, TypeError):
                label_tr, next_step = "Henüz işlenmedi", profile.get("next_action") or ""
            label, column = TEAM_STATUS.get(label_tr, (label_tr, "active"))
            if not order and column == "won":
                label, column = "Booked in CRM", "closed"
            crm_stage = profile.get("deal_stage")
            if column == "new" and crm_stage in CRM_ACTIVE_STAGES:
                label_tr = CRM_STAGE_TR[crm_stage]
                label, column = CRM_ACTIVE_STAGES[crm_stage], "active"
            elif lid in contact and column == "new":
                label_tr = "Akış sürüyor"
                label, column = TEAM_STATUS[label_tr]
            quote = (quote_by_id.get(order.get("quote_id")) if order else None) or quotes.get(lid) or state.get("quote") or {}
            tier = (order or quote).get("tier_id") or state.get("tier") or rec.get("interested_tier")
            eligibility = eligible.get((lid, tier)) or (state.get("eligibility") or {}).get("state")
            if eligibility == "pending" and not order and column in {"active", "new"}:
                label_tr = "Uygunluk kararı bekleniyor"
                label, column = TEAM_STATUS[label_tr]
            acts = activity.get(lid, [])
            due = min((a["due_at"] for a in acts if a.get("due_at")), default=None)
            allowed = [c for c in ("voice", "whatsapp", "email")
                       if perms.get(c) and not perms.get("opted_out_all") and not {"all", c} & blocked]
            row = {
                "lead_id": lid, "name": profile.get("name") or rec.get("name"), "status": label, "status_tr": label_tr,
                "column": column, "next": next_step, "due_at": due,
                "deal_stage": profile.get("deal_stage"), "deal_stage_tr": CRM_STAGE_TR.get(profile.get("deal_stage")),
                "segment": rec.get("segment"), "tier": tier, "source": rec.get("source"), "consent_source": rec.get("consent_source"),
                "also_speaks": rec.get("also_speaks") or [],
                "budget_usd": dec(rec.get("budget_usd")), "language": rec.get("preferred_language"),
                "city": (rec.get("location") or {}).get("city"), "country": (rec.get("location") or {}).get("country"),
                "intent": rec.get("intent_score"), "key_objection": profile.get("key_objection"),
                "allowed": allowed, "opted_out": bool(perms.get("opted_out_all") or "all" in blocked),
                "stage": state.get("stage"), "terminal": state.get("terminal"), "handoff": state.get("handoff"),
                "quote_usd": dec(quote.get("final_price_usd")), "campaign": quote.get("campaign_code"),
                "order": ({"order_id": order.get("order_id"), "state": order.get("state"), "amount_usd": dec(order.get("amount_usd"))}
                          if order else None),
                "eligibility": eligibility, "contacted": lid in contact,
                "last_seq": last_seq.get(lid, 0), "worked": bool(state),
                "activities": acts[-12:], "pending_crm": sum(1 for a in acts if not a["synced"]),
            }
            rows.append(row)
            if column == "handoff" or any(a["type"] == "follow_up_task" for a in acts):
                tasks.append({"lead_id": lid, "name": row["name"], "kind": "handoff",
                              "text": next_step, "due_at": due, "status": label})
            elif column == "waiting":
                tasks.append({"lead_id": lid, "name": row["name"], "kind": "waiting",
                              "text": label, "due_at": due, "status": label})
        tasks.sort(key=lambda t: (t["kind"] != "handoff", t["due_at"] or "~", t["lead_id"]))
        confirmed = [o for o in active_orders if o["state"] == "confirmed_mock"]
        kpis = {
            "customers": len(rows),
            "worked": sum(r["worked"] for r in rows),
            "contacted": sum(r["contacted"] for r in rows),
            "quotes": sum(r["quote_usd"] is not None for r in rows),
            "won": len(confirmed),
            "won_customers": len({o["lead_id"] for o in confirmed}),
            "revenue_usd": dec(sum((Decimal(str(o["amount_usd"])) for o in confirmed), Decimal("0"))),
            "awaiting_approval": len(active_orders) - len(confirmed),
            "eligibility_review": sum(1 for r in rows if r["status_tr"] == "Uygunluk kararı bekleniyor"),
            "handoffs": sum(1 for r in rows if r["column"] == "handoff"),
            "do_not_contact": sum(1 for r in rows if r["opted_out"]),
            "pending_crm": sum(r["pending_crm"] for r in rows),
        }
        return {"rows": rows, "tasks": tasks, "kpis": kpis,
                "columns": [{"id": "new", "label": "Not contacted"}, {"id": "active", "label": "Active pipeline"},
                            {"id": "waiting", "label": "Waiting"}, {"id": "won", "label": "Won"},
                            {"id": "handoff", "label": "Human handoff"}, {"id": "closed", "label": "Closed"}],
                "source": "Orders and permissions come from the sandbox run. Contact counts use the events visible in the ledger.",
                "quotes_truncated": current["quotes"].get("truncated", False)}

    def optout_report(self):
        """Contacts the sandbox recorded AFTER a customer opted out, on the opted-out scope.

        Opt-out moments: CRM opted_out_all (counts from the start, conservative), or a customer
        sentence that the agent's own opt_out() classifies, in a message or in the voice call.
        """
        raw = self.raw
        turns_by_sim, starts = {}, {}
        for w in raw["outbox"]:
            method, path, body = w["request"]
            if path == "simulations/start" and w["response"]:
                starts[w["response"].get("simulation_id")] = w
            elif path.startswith("simulations/") and path.endswith("/turns"):
                turns_by_sim.setdefault(path.split("/")[1], []).append(w)
        points, contacts, seen_turns = {}, {}, {}
        for lid, p in raw["profiles"].items():
            if (p.get("permissions") or {}).get("opted_out_all"):
                points.setdefault(lid, []).append({"seq": 0, "scope": "all", "source": "crm"})
        for e in sorted(raw["events"], key=lambda e: (e.get("sequence") or 0, e["rowid"])):
            lid, kind, seq = e.get("lead_id"), e.get("event_type"), e.get("sequence") or 0
            texts = []
            if kind == "message.received" and customer_inbound(e):
                texts.append(((inbound(e) or {}).get("text") or "", e.get("channel") or "email"))
            elif kind == "simulation.started":
                greet = ((starts.get(e.get("simulation_id")) or {}).get("response") or {}).get("next", {}).get("text")
                texts.append((greet or "", "voice"))
                contacts.setdefault(lid, []).append({"seq": seq, "channel": "voice", "type": kind})
            elif kind == "simulation.turn":
                sim = e.get("simulation_id")
                index = seen_turns[sim] = seen_turns.get(sim, -1) + 1
                contacts.setdefault(lid, []).append({"seq": seq, "channel": "voice", "type": kind})
                rows = turns_by_sim.get(sim, [])
                if index < len(rows):
                    texts.append((((rows[index]["response"] or {}).get("next") or {}).get("text") or "", "voice"))
            elif kind == "message.queued":
                contacts.setdefault(lid, []).append({"seq": seq, "channel": e.get("channel"), "type": kind})
            for text, channel in texts:
                scope = opt_out(text, channel) if text else None
                if scope:
                    points.setdefault(lid, []).append({"seq": seq, "scope": scope, "source": channel, "text": text})
        violations = []
        for lid, marks in points.items():
            for c in contacts.get(lid, []):
                if any(c["seq"] > m["seq"] and m["scope"] in {"all", c["channel"]} for m in marks):
                    violations.append({"lead_id": lid, **c})
        return {"customers": [{"lead_id": lid, "optouts": marks} for lid, marks in sorted(points.items())],
                "contacts_after_optout": violations}

    # ------------------------------------------------------------------ whole snapshot
    def build(self, focus: str | None):
        raw, run = self.raw, self.run
        current, audit, orders = self.sandbox()
        try:
            self.agenda = self.view.pages("agenda")
        except Exception:
            self.agenda = []
        states = raw["states"]
        last_seq = {}
        for e in raw["events"]:
            if e.get("lead_id"):
                last_seq[e["lead_id"]] = max(last_seq.get(e["lead_id"], 0), e.get("sequence") or 0)
        leads = sorted(
            ({"lead_id": lid, "name": raw["profiles"].get(lid, {}).get("name"), "stage": s.get("stage"),
              "terminal": s.get("terminal"), "order_id": s.get("order_id"), "last_seq": last_seq.get(lid, 0)}
             for lid, s in states.items()),
            key=lambda r: (-r["last_seq"], r["lead_id"]),
        )
        if focus is None and leads:
            focus = leads[0]["lead_id"]
        elif focus not in states:
            focus = None
        confirmed = [o for o in orders if o.get("state") == "confirmed_mock"]
        per_lead = Counter(o["lead_id"] for o in orders if o.get("state") != "cancelled")
        agent_orders = {s["order_id"] for s in states.values() if s.get("order_id")}
        feed = self.view.events(run) if self.view.environment == "dev" else raw["events"]
        feed = sorted(feed, key=lambda event: event.get("sequence") or 0)
        queued = {msg_id(e): e for e in feed if e.get("event_type") == "message.queued"}
        sent_text = {w["response"]["message_id"]: w["request"][2].get("text") for w in raw["outbox"]
                     if w["request"][1] == "messages" and w["response"] and w["response"].get("message_id")}

        def summary(e):
            kind = e.get("event_type")
            payload = e.get("payload") or {}
            if kind in {"simulation.turn", "message.received"} and payload.get("text"):
                return payload["text"]
            if kind == "message.received":
                return (inbound(e) or {}).get("text") or kind
            if kind == "message.queued":
                return sent_text.get(msg_id(e)) or msg_id(e) or kind
            for field in ("order_id", "hold_id", "quote_id", "simulation_id", "message_id"):
                value = e.get(field) or payload.get(field)
                if value:
                    return f"{field} {value}"
            return kind

        ledger = [{"seq": e.get("sequence"), "type": e.get("event_type"), "lead_id": e.get("lead_id"),
                   "channel": e.get("channel") or (e.get("payload") or {}).get("channel") or ("voice" if e.get("event_type", "").startswith("simulation.") else None) or (queued.get(msg_id(e)) or {}).get("channel"), "at": e.get("occurred_at"),
                   "summary": summary(e), "event_id": e.get("event_id"), "data": e} for e in feed[-2000:]]
        attach_order_evidence(ledger, orders, run, states)
        writes = [{"rowid": w["rowid"], "action": write_action(w["request"][1], w["request"][0]), "method": w["request"][0],
                   "path": w["request"][1], "lead_id": (w["request"][2] or {}).get("lead_id"),
                   "dispatched": w["key"] in raw["dispatched"], "answered": w["response"] is not None, "key": w["key"]}
                  for w in raw["outbox"][-1000:]]
        stages = Counter(s.get("stage", "start") for s in states.values())
        optout_report = self.optout_report()
        return {
            "meta": {
                "schema": SCHEMA, "mode": "live", "generated_at": now_iso(), "environment": self.view.environment,
                "run_id": run, "run_kind": current.get("kind"), "sandbox_clock": current["clock"]["now"],
                "clock_ticks": self.view.ticking_clock, "business_version": current.get("business_version"),
                "db": str(self.db_path.relative_to(ROOT)) if self.db_path.is_relative_to(ROOT) else self.db_path.name,
                "runs_in_db": len(raw["runs"]), "events": len(feed),
                "max_sequence": max((e.get("sequence") or 0 for e in feed), default=0),
                "cursor": raw["cursor"], "unknown_event_types": raw["unknown_events"],
                "sandbox_errors": list(self.view.errors[-5:]),
            },
            "metrics": {
                "confirmed_orders": len(confirmed),
                "revenue_usd": dec(sum((Decimal(str(o.get("amount_usd", 0))) for o in confirmed), Decimal("0"))),
                "pending_approvals": sum(1 for o in orders if o.get("state") == "pending_approval"),
                "blocked_contact_attempts": len(audit),
                # Orders the agent recorded that the server shows as confirmed (pending approvals counted separately).
                "agent_verified_orders": len(agent_orders & {o.get("order_id") for o in confirmed}),
                "agent_matches_sandbox": agent_orders <= {o.get("order_id") for o in orders},
                "max_orders_per_customer": max(per_lead.values(), default=0),
                "customers_worked": len(states),
                "stages": dict(stages),
                "handoffs": sum(1 for s in states.values() if s.get("handoff")),
                "opted_out_customers": len(optout_report["customers"]),
                "contacts_after_optout": len(optout_report["contacts_after_optout"]),
            },
            "optouts": optout_report,
            "crm": self.crm(orders, feed),
            "leads": leads,
            "focus_lead_id": focus,
            "lead": self.lead_view(focus, states[focus], current, audit, orders) if focus else None,
            "ledger": ledger,
            "writes": writes,
            "audit": audit[-200:],
            "scores": latest_scores(),
            "hosted_lab": hosted_lab_runs(),
            "persona_rounds": persona_rounds(),
            "drills": drills(self.drills_dir),
        }
