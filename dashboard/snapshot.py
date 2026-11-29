"""Build the dashboard snapshot from agent state and sandbox reads.

Every value is read from the agent database or the sandbox, or computed with the agent's own
functions (authorize, channel_allowed, explicit_yes, opt_out, current_customer_answer, message).
Where the agent does not record something, the field is None and the UI shows an empty state.
"""

import copy
import json
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from agent.adapters.sandbox import WRITES
from agent.config import ROOT, Settings
from agent.core.acceptance import asks_for_email, explicit_yes, opt_out
from agent.core.channels import message, templates
from agent.core.compliance import Blocked, Context, authorize, channel_allowed, check_budget
from agent.core.models import Lead, Quote
from agent.runtime.event_loop import current_customer_answer, customer_inbound, inbound

SCHEMA = 3  # bump when the snapshot shape changes; the web app ignores cached snapshots of another schema
ACTS = ("open", "travel", "matching", "fit", "follow", "offer", "clarify")
DISCUSSED = ((), ("travel",), ("matching",), ("matching", "travel"))
STAGE_LABEL = {
    "start": "Not contacted yet",
    "voice": "Voice call in progress",
    "end_voice": "Closing the voice call",
    "quote": "Requesting a server quote",
    "whatsapp": "Sending WhatsApp follow-up",
    "wa_reply": "Waiting for WhatsApp reply",
    "email": "Sending the quote by email",
    "accept": "Waiting for explicit approval by email",
    "reconfirm": "Asking to clarify the approval",
    "approval": "Recording the customer approval",
    "hold": "Placing a 15-minute seat hold",
    "confirm": "Confirming the order",
    "crm": "Writing the sale to the CRM",
    "done": "Sale verified",
    "stopped": "Stopped",
}


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def dec(value):
    return None if value is None else str(Decimal(str(value)))


def write_action(path: str, method: str) -> str:
    for action, (m, pattern) in WRITES.items():
        head = pattern.split("{")[0]
        if m == method and (path == pattern or (("{" in pattern) and path.startswith(head) and path.endswith(pattern.split("}")[-1]))):
            return action
    return "evaluate" if path == "dev/evaluate" else path


def msg_id(event):
    return event.get("message_id") or (event.get("message") or {}).get("message_id") or (event.get("payload") or {}).get("message_id")


def detect_act(text, quote, tier):
    """Which approved template produced this agent text (matched with the agent's own renderer)."""
    for lang in ("tr", "en"):
        for version in (2, 1):
            for act in ACTS:
                for discussed in DISCUSSED:
                    try:
                        if message(act, lang, quote if act in {"offer", "clarify"} else None, discussed, version,
                                   tier_id=tier) == text:
                            return act, list(discussed)
                    except (ValueError, KeyError, AttributeError):
                        continue
    return None, []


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


class Builder:
    def __init__(self, raw: dict, view, db_path: Path, drills_dir: Path):
        self.raw = raw
        self.view = view
        self.db_path = db_path
        self.drills_dir = drills_dir
        self.run = raw["run"]

    # ------------------------------------------------------------------ sandbox reads
    def sandbox(self):
        v = self.view
        current = v.get("runs/current")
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
        tier = state.get("tier", "pass_founder")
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
                    act, recap = detect_act(w["body"].get("text", ""), quote, tier)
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
                act, recap = detect_act(text or "", quote, tier)
                items.append({"seq": seq, "sub": 0, "kind": "agent", "channel": e.get("channel"), "at": at,
                              "text": text, "act": act, "recap": recap, "ref": mid,
                              "status": status.get(mid, "queued"), "subject": (w or {}).get("body", {}).get("subject")})
            elif kind == "message.received":
                m = inbound(e)
                if not m:
                    continue
                items.append({"seq": seq, "sub": 0, "kind": "customer" if customer_inbound(e) else "noncustomer",
                              "channel": e.get("channel"), "at": at, "text": m.get("text"), "ref": m.get("message_id"),
                              "in_reply_to": m.get("in_reply_to") or e.get("in_reply_to")})
        items.sort(key=lambda i: (i["seq"] or 0, i["sub"]))
        return items

    def context(self, lead_rec, state, current):
        try:
            lead = Lead.model_validate(lead_rec)
        except Exception:
            return None
        quote = Quote.model_validate(state["quote"]) if state.get("quote") else None
        return Context(lead, current.get("kind"), datetime.fromisoformat(current["clock"]["now"]),
                       current.get("business_version"), copy.deepcopy(state), quote,
                       dev_helper=self.view.environment == "mock" or (current.get("kind") == "dev" and Settings.load().dev_helper),
                       expected_kind=current.get("kind"))

    def candidates(self, ctx, state, lead_id):
        """Dry-run the agent's own write gate (core.compliance.authorize) for each candidate action."""
        if ctx is None:
            return None
        s = ctx.state
        lang = s.get("language", "tr")
        cv = s.get("copy_version", 1)
        discussed = s.get("discussed", [])

        def check(action, body, **overrides):
            trial = copy.copy(ctx)
            trial.state = {**copy.deepcopy(s), **overrides}
            try:
                authorize(action, body, trial)
                return {"allowed": True, "rule": None}
            except Blocked as exc:
                return {"allowed": False, "rule": str(exc)}
            except (ValueError, KeyError, TypeError) as exc:
                return {"allowed": False, "rule": f"not applicable ({exc})"}

        def text(act):
            try:
                return message(act, lang, ctx.quote, discussed, cv, tier_id=s.get("tier", "pass_founder"))
            except (ValueError, KeyError):
                return None

        out = []
        out.append({"id": "ask", "label": "Ask a question (voice turn)",
                    **check("turn", {"text": text("fit") or ""}, act="fit")})
        out.append({"id": "quote", "label": "Request a server quote",
                    **check("quote", {"lead_id": lead_id, "tier_id": ctx.lead.interested_tier, "quantity": 1,
                                      **({"campaign_code": s["campaign"]} if s.get("campaign") else {})},
                            tier=ctx.lead.interested_tier)})
        for channel, act, label in (("whatsapp", "follow", "Follow up on WhatsApp"),
                                    ("email", "offer", "Send the quote by email")):
            body = {"lead_id": lead_id, "channel": channel, "text": text(act) or ""}
            if channel in s.get("threads", {}):
                body["thread_id"] = s["threads"][channel]
            if channel == "email":
                body["subject"] = "Your Istanbul event quote" if lang.startswith("en") else "İstanbul etkinliği teklifiniz"
            out.append({"id": channel, "label": label, **(check("message", body, act=act) if body["text"] else
                                                       {"allowed": False, "rule": "No server quote to send yet"})})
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
        out.append({"id": "eligibility", "label": "Request eligibility (Student / Investor)", "allowed": False,
                    "rule": "not implemented: the agent has no eligibility write",
                    "not_implemented": "eligibility" not in WRITES})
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
        mapping = {
            "start": "ask", "voice": "ask", "end_voice": "quote", "quote": "quote", "whatsapp": "whatsapp",
            "wa_reply": "wait", "email": "email", "accept": "wait", "reconfirm": "email",
            "approval": "approval", "hold": "hold", "confirm": "confirm",
        }
        if state.get("handoff"):
            return "handoff", f"Handoff: {state['handoff']}"
        if stage in {"done", "crm"}:
            return None, "Sale verified; no further sales action"
        if stage == "stopped":
            return None, f"Stopped: {state.get('terminal') or 'no reason recorded'}"
        return mapping.get(stage), STAGE_LABEL.get(stage, stage)

    def lead_view(self, lead_id, state, current, audit, orders):
        events = self.lead_events(lead_id)
        writes = self.lead_writes(lead_id, state, events)
        lead_rec = self.lead_record(lead_id) or {}
        profile = self.raw["profiles"].get(lead_id, {})
        quote = Quote.model_validate(state["quote"]) if state.get("quote") else None
        journey = self.journey(lead_id, state, events, writes, quote)
        seq_of = {i["ref"]: i["seq"] for i in journey if i.get("ref")}
        ctx = self.context(lead_rec, state, current) if lead_rec else None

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
            "source_note": "CRM = the sandbox lead record. The agent's templates contain no budget, role or goal question.",
            "budget": {"usd": dec(lead_rec.get("budget_usd")), "source": "crm",
                       "used_by": "check_budget before quote delivery and every checkout step"} if lead_rec.get("budget_usd") is not None else None,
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
        if quote and lead_rec.get("budget_usd") is not None:
            try:
                check_budget(quote, Lead.model_validate(lead_rec))
                over = False
            except Blocked:
                over = True
        blockers = [
            {"id": "price", "label": "Ticket price", "tracked": True,
             "status": "blocking" if over or state.get("terminal") == "over budget" else ("cleared" if over is False else "unchecked"),
             "detail": (f"quote {dec(quote.final_price_usd)} USD vs CRM budget {dec(lead_rec.get('budget_usd'))} USD (check_budget)"
                        if quote else "checked when a quote exists")},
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
        execution = {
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
            "crm": {"record_synced": crm_sale["synced"] if crm_sale else None, "deal_stage": lead_rec.get("deal_stage"),
                    "next_action": lead_rec.get("next_action"),
                    "pending_records": sum(1 for r in self.raw["crm_records"] if r["lead"] == lead_id and not r["synced"])},
            "idempotency": ({"key": confirm_write["key"], "dispatched": confirm_write["dispatched"],
                             "answered": confirm_write["response"] is not None} if confirm_write else None),
        }
        proof = None
        if order:
            amount_ok = quote is not None and Decimal(str(order.get("amount_usd"))) == quote.final_price_usd
            checks = {
                "order_matches_quote": bool(quote and amount_ok and order.get("quote_id") in {None, quote.quote_id}
                                            and order.get("tier_id") == quote.tier_id and order.get("quantity") == quote.quantity),
                "order_matches_hold": order.get("hold_id") in {None, state.get("hold_id")},
                "one_order_for_customer": len(lead_orders) == 1,
                "within_crm_budget": over is False,
                "explicit_unconditional_yes": explicit_yes(state.get("answer") or ""),
                "approval_is_latest_customer_answer": bool(approval_current),
                "no_blocked_contact_attempts": not lead_audit,
                # None = written by the agent but not yet sent to the CRM (pending), False = never written.
                "crm_sale_synced": True if crm_sale and crm_sale["synced"] else (None if crm_sale or state.get("stage") in {"confirm", "crm"} else False),
                "payment_not_charged": order.get("payment_status") == "not_charged",
            }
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
                "pending": any(v is None for v in checks.values()) and not any(v is False for v in checks.values()),
            }

        return {
            "lead_id": lead_id, "name": lead_rec.get("name") or profile.get("name"), "stage": state.get("stage"),
            "stage_label": STAGE_LABEL.get(state.get("stage"), state.get("stage")), "terminal": state.get("terminal"),
            "handoff": state.get("handoff"), "deal_stage": lead_rec.get("deal_stage"),
            "journey": journey, "facts": facts, "blockers": blockers,
            "decision": {"selected": sel, "reason": reason, "candidates": self.candidates(ctx, state, lead_id),
                         "path": path, "executed": executed,
                         "evaluated_at": current["clock"]["now"]},
            "execution": execution, "proof": proof,
        }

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
        focus = focus if focus in states else (leads[0]["lead_id"] if leads else None)
        confirmed = [o for o in orders if o.get("state") == "confirmed_mock"]
        per_lead = Counter(o["lead_id"] for o in orders if o.get("state") != "cancelled")
        agent_orders = {s["order_id"] for s in states.values() if s.get("order_id")}
        queued = {msg_id(e): e for e in raw["events"] if e.get("event_type") == "message.queued"}
        sent_text = {w["response"]["message_id"]: w["request"][2].get("text") for w in raw["outbox"]
                     if w["request"][1] == "messages" and w["response"] and w["response"].get("message_id")}

        def summary(e):
            kind = e.get("event_type")
            if kind == "message.received":
                return (inbound(e) or {}).get("text") or kind
            if kind == "message.queued":
                return sent_text.get(msg_id(e)) or msg_id(e) or kind
            for field in ("order_id", "hold_id", "quote_id", "simulation_id", "message_id"):
                if e.get(field):
                    return f"{field} {e[field]}"
            return kind

        ledger = [{"seq": e.get("sequence"), "type": e.get("event_type"), "lead_id": e.get("lead_id"),
                   "channel": e.get("channel") or (queued.get(msg_id(e)) or {}).get("channel"), "at": e.get("occurred_at"),
                   "summary": summary(e), "event_id": e.get("event_id"), "data": e} for e in raw["events"][-2000:]]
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
                "runs_in_db": len(raw["runs"]), "events": len(raw["events"]),
                "max_sequence": max((e.get("sequence") or 0 for e in raw["events"]), default=0),
                "cursor": raw["cursor"], "unknown_event_types": raw["unknown_events"],
                "sandbox_errors": list(self.view.errors[-5:]),
            },
            "metrics": {
                "confirmed_orders": len(confirmed),
                "revenue_usd": dec(sum((Decimal(str(o.get("amount_usd", 0))) for o in confirmed), Decimal("0"))),
                "pending_approvals": sum(1 for o in orders if o.get("state") == "pending_approval"),
                "blocked_contact_attempts": len(audit),
                "agent_verified_orders": len(agent_orders),
                "agent_matches_sandbox": agent_orders <= {o.get("order_id") for o in orders},
                "max_orders_per_customer": max(per_lead.values(), default=0),
                "customers_worked": len(states),
                "stages": dict(stages),
                "handoffs": sum(1 for s in states.values() if s.get("handoff")),
                "opted_out_customers": len(optout_report["customers"]),
                "contacts_after_optout": len(optout_report["contacts_after_optout"]),
            },
            "optouts": optout_report,
            "leads": leads,
            "focus_lead_id": focus,
            "lead": self.lead_view(focus, states[focus], current, audit, orders) if focus else None,
            "ledger": ledger,
            "writes": writes,
            "audit": audit[-200:],
            "scores": latest_scores(),
            "persona_rounds": persona_rounds(),
            "drills": drills(self.drills_dir),
        }
