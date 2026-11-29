"""Offline HTTP contract fixture. All identities and resources are synthetic."""
import json
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import httpx

from agent.config import ROOT
from agent.core.privacy import redact_fields


class Fault(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code


def check(condition, status, code):
    if not condition:
        raise Fault(status, code)


def uid(prefix):
    return prefix + "_" + uuid4().hex[:16]


class MockSandbox:
    def __init__(self, connection=None):
        self.seed = json.loads((ROOT / "data/seed/seed.json").read_text(encoding="utf8"))
        leads = json.loads((ROOT / "data/seed/leads.json").read_text(encoding="utf8"))
        self.db = connection
        self.data = dict(run_id=uid("mock"), kind="dev", now=self.seed["today"] + "T10:00:00+00:00",
                         leads={l["id"]: l for l in leads}, quotes={}, holds={}, orders={}, approvals={},
                         messages={}, sessions={}, events=[], audit=[], replay={}, activities=[], version=1)
        if self.db is not None:
            self.db.execute("CREATE TABLE IF NOT EXISTS mock_world(id INTEGER PRIMARY KEY, data TEXT)")
            row = self.db.execute("SELECT data FROM mock_world WHERE id=1").fetchone()
            if row:
                self.data = json.loads(row[0])
            self.persist()
        self.data.setdefault("eligibility-requests", {})
        self.calls = []
        self.lose_confirm = False
        self.duplicate_events = True
        self.email_reply = "Evet, siparişi onaylıyorum."
        self.wa_reply = "Teklifi e-posta ile gönderir misiniz?"
        self.transport = httpx.MockTransport(self.handle)

    def persist(self):
        if self.db is not None:
            with self.db:
                snapshot = json.dumps(redact_fields(self.data))
                self.db.execute("INSERT OR REPLACE INTO mock_world VALUES(1,?)", (snapshot,))

    @property
    def now(self):
        return datetime.fromisoformat(self.data["now"])

    def event(self, kind, lead, **fields):
        events = self.data["events"]
        e = dict(event_id=uid("evt"), event_type=kind, run_id=self.data["run_id"], lead_id=lead,
                 sequence=len(events) + 1, occurred_at=self.data["now"], **fields)
        events.append(e)
        return e

    def permit(self, lead, channel):
        p = lead["permissions"]
        if p["opted_out_all"] or not p[channel]:
            self.data["audit"].append({"lead_id": lead["id"], "channel": channel})
            raise Fault(403, "OPTED_OUT" if p["opted_out_all"] else "CHANNEL_CONSENT_REQUIRED")

    def decide_eligibility(self, request_id, state):
        check(state in {"approved", "rejected"}, 422, "VALIDATION_ERROR")
        row = self.data["eligibility-requests"][request_id]
        row["state"] = state
        self.event("eligibility." + state, row["lead_id"], payload=dict(row))
        self.persist()

    def handle(self, req):
        path = req.url.path.removeprefix("/api/v1/")
        method = req.method
        b = json.loads(req.content or "{}")
        idem = req.headers.get("Idempotency-Key")
        self.calls.append((method, path, b, idem))
        headers = {"X-Request-Id": uid("req"), "X-Business-Version": str(self.data["version"])}
        try:
            check(req.headers.get("Authorization", "").startswith("Bearer "), 401, "UNAUTHENTICATED")
            if method == "GET":
                status, result = 200, self.get(path, req.url.params)
                if path.startswith("leads/") and path.count("/") == 1:
                    headers["ETag"] = f'"{result["version"]}"'
            else:
                check(idem, 400, "BAD_REQUEST")
                signature = [method, path, b]
                saved = self.data["replay"].get(idem)
                if saved:
                    check(saved[0] == signature, 422, "IDEMPOTENCY_CONFLICT")
                    status, result = saved[1:]
                    headers["Idempotent-Replayed"] = "true"
                else:
                    status, result = self.post(path, b, req.headers, method)
                    self.data["replay"][idem] = [signature, status, json.loads(json.dumps(result))]
                self.persist()
                if path == "orders/confirm" and self.lose_confirm:
                    self.lose_confirm = False
                    raise httpx.ReadTimeout("Simulated lost confirmation", request=req)
        except Fault as err:
            self.persist()
            status, result = err.status, {"error": {"code": err.code, "message": err.code, "retryable": False}}
        return httpx.Response(status, json=result, headers=headers)

    def page(self, rows, params):
        start = int(params.get("cursor", 0))
        limit = max(1, min(200, int(params.get("limit", 100))))
        end = start + limit
        return {"data": rows[start:end], "next_cursor": str(end) if end < len(rows) else None, "has_more": end < len(rows)}

    def inventory(self, tier):
        tid = tier["id"]
        held = tier["held"] + sum(h["quantity"] for h in self.data["holds"].values()
                                  if h["tier_id"] == tid and h["state"] == "active"
                                  and datetime.fromisoformat(h["expires_at"]) > self.now)
        confirmed = tier["confirmed"] + sum(o["quantity"] for o in self.data["orders"].values() if o["tier_id"] == tid)
        available = tier["capacity"] - confirmed - held
        return dict(capacity=tier["capacity"], confirmed=confirmed, held=held, available=available,
                    state="open" if available > 0 else "sold_out")

    def check_eligibility(self, lead_id, tier):
        if tier["requires_approval"]:
            check(any(r["lead_id"] == lead_id and r["tier_id"] == tier["id"] and r["state"] == "approved"
                      for r in self.data["eligibility-requests"].values()), 409, "ELIGIBILITY_NOT_MET")

    def snapshot(self):
        d = self.data
        result = dict(run={"run_id": d["run_id"], "kind": d["kind"]}, as_of=d["now"],
                      last_event_sequence=max((e["sequence"] for e in d["events"]), default=0),
                      availability=[{"tier_id": t["id"], **self.inventory(t)} for t in self.seed["tiers"]],
                      leads=[{"lead_id": v["id"], "deal_stage": v["deal_stage"], "permissions": v["permissions"],
                              "version": v["version"]} for v in d["leads"].values()],
                      counts={"messages_by_status": Counter(m["status"] for m in d["messages"].values()),
                              "simulations_by_state": Counter("in_progress" if s["active"] else "completed"
                                                              for s in d["sessions"].values()),
                              "activities": len(d["activities"])})
        for key in ("orders", "holds", "quotes"):
            rows = list(d[key].values())
            result[key] = {"items": rows[-200:][::-1], "truncated": len(rows) > 200}
        return result

    def get(self, path, params):
        d = self.data
        if path == "me":
            return {"run_id": d["run_id"], "role": "team", "team_id": "team_mock", "scopes": ["read", "write"]}
        if path == "runs/current":
            return {"run_id": d["run_id"], "kind": d["kind"], "clock": {"now": d["now"]}, "business_version": d["version"]}
        if path == "events":
            start = int(params.get("after", 0))
            rows = d["events"][start:start + int(params.get("limit", 200))]
            end = start + len(rows)
            return {"data": [e for e in rows for _ in range(1 + self.duplicate_events)],
                    "next_cursor": str(end), "has_more": end < len(d["events"]), "poll_after_ms": 5}
        if path == f'runs/{d["run_id"]}/audit':
            return self.page(d["audit"], params)
        if path == f'runs/{d["run_id"]}/state':
            return self.snapshot()
        if path in {"tickets", "campaigns", "agenda", "faq", "meeting-slots"}:
            if path == "tickets":
                rows = []
                for tier in self.seed["tiers"]:
                    availability = self.inventory(tier)
                    rows.append({**tier, **availability, "availability": availability})
                return {**self.page(rows, params), "as_of": d["now"]}
            return self.page(self.seed[{"tickets": "tiers", "meeting-slots": "meetingSlots"}.get(path, path)], params)
        if path in {"event", "policies"}:
            return self.seed[path]
        if path == "eligibility-requests":
            return {"data": [r for r in d.get(path, {}).values()
                             if all(r.get(k) == v for k, v in params.items() if k in {"state", "lead_id"})]}
        if path in {"leads", "orders", "messages"}:
            rows = [v for v in d[path].values() if not params.get("lead_id") or v.get("lead_id") == params["lead_id"]]
            return self.page(rows, params)
        if path.startswith("leads/") and path.endswith("/timeline"):
            lid = path.split("/")[1]
            check(lid in d["leads"], 404, "LEAD_NOT_FOUND")
            rows = []
            resources = {
                "simulation.started": ("call", "simulation_id", "sessions"),
                "quote.created": ("quote", "quote_id", "quotes"),
                "ticket_hold.created": ("hold", "hold_id", "holds"),
                "order.confirmed_mock": ("order", "order_id", "orders"),
                "message.queued": ("message", "message_id", "messages"),
            }
            for event in d["events"]:
                if event["lead_id"] != lid:
                    continue
                kind = event["event_type"]
                if kind in resources:
                    kind, field, group = resources[kind]
                    rid = event[field]
                    data = d[group][rid]
                elif kind == "message.received":
                    data = event["message"]
                    kind, rid = "message", data["message_id"]
                else:
                    continue
                rows.append((event["sequence"], dict(kind=kind, id=rid, at=event["occurred_at"], data=data)))
            for sequence, at, activity in d.get("timeline_activities", []):
                if activity["lead_id"] == lid:
                    rows.append((sequence, dict(kind="activity", id=activity["activity_id"], at=at, data=activity)))
            rows.sort(key=lambda row: row[0])
            ordered = [r for _, r in rows]
            return self.page(ordered[::-1] if params.get("order") == "desc" else ordered, params)
        group, _, ident = path.partition("/")
        group = "holds" if group == "ticket-holds" else group
        if group in {"leads", "quotes", "holds", "orders", "messages"} and ident in d[group]:
            return d[group][ident]
        raise Fault(404, "NOT_FOUND")

    def post(self, path, b, headers, method):
        d = self.data
        if path.startswith("dev/"):
            check(d["kind"] == "dev", 404, "NOT_FOUND")
        lead = d["leads"].get(b.get("lead_id"))
        if path == "simulations/start":
            check(lead, 404, "LEAD_NOT_FOUND")
            self.permit(lead, "voice")
            sid = uid("sim")
            check(not any(s["lead"] == lead["id"] and s["active"] for s in d["sessions"].values()), 409, "SIMULATION_ALREADY_ACTIVE")
            d["sessions"][sid] = {"lead": lead["id"], "turns": 0, "active": True}
            self.event("simulation.started", lead["id"], simulation_id=sid)
            return 202, {"simulation_id": sid, "state": "in_progress", "audio": "none", "human_participant": False,
                         "next": {"turn_id": uid("turn"), "seq": 1, "speaker": "customer", "text": "Merhaba, buyurun."}}
        if path.startswith("simulations/"):
            _, sid, verb = path.split("/")
            session = d["sessions"].get(sid)
            check(session and session["active"], 409, "SIMULATION_NOT_ACTIVE")
            lid = session["lead"]
            if verb == "end":
                session["active"] = False
                self.event("simulation.completed", lid, simulation_id=sid)
                return 200, {"state": "completed", "disposition": b["disposition"]}
            check(verb == "turns", 404, "NOT_FOUND")
            self.permit(d["leads"][lid], "voice")
            preferred = d["leads"][lid]["interested_tier"]
            ticket_name = next(t["name"] for t in self.seed["tiers"] if t["id"] == preferred)
            replies = ["Uçak ve otel dahil mi?", "Yatırımcı görüşmesi garanti mi?",
                       f"{ticket_name} teklifini istiyorum. Ayrıntılar için WhatsApp üzerinden yazabilirsiniz."]
            reply = replies[min(session["turns"], 2)]
            session["turns"] += 1
            self.event("simulation.turn", lid, simulation_id=sid)
            return 202, {"turn_id": uid("turn"), "next": {"turn_id": uid("turn"), "speaker": "customer", "text": reply}}
        if path == "eligibility-requests":
            check(lead, 404, "LEAD_NOT_FOUND")
            tier = next((t for t in self.seed["tiers"] if t["id"] == b["tier_id"]), None)
            check(tier, 404, "TIER_NOT_FOUND")
            check(tier["requires_approval"], 422, "VALIDATION_ERROR")
            for row in d[path].values():
                if row["lead_id"] == lead["id"] and row["tier_id"] == tier["id"]:
                    return 200, row
            rid = uid("orq")
            row = dict(request_id=rid, kind="eligibility", lead_id=lead["id"], tier_id=tier["id"], state="requested")
            d[path][rid] = row
            return 201, row
        if path == "quotes":
            check(lead, 404, "LEAD_NOT_FOUND")
            tier = next((t for t in self.seed["tiers"] if t["id"] == b["tier_id"]), None)
            check(tier, 404, "TIER_NOT_FOUND")
            self.check_eligibility(lead["id"], tier)
            qty = b.get("quantity", 1)
            check(isinstance(qty, int) and 1 <= qty <= 10, 422, "VALIDATION_ERROR")
            check(self.inventory(tier)["available"] >= qty, 409, "TIER_SOLD_OUT")
            code = b.get("campaign_code")
            check(not isinstance(code, list), 422, "DISCOUNT_NOT_COMBINABLE")
            base = Decimal(tier["price_usd"]) * qty
            eligible = []
            for c in self.seed["campaigns"]:
                if (c.get("active", True) and tier["id"] in c["eligible_tiers"] and datetime.fromisoformat(c["starts_at"]) <= self.now <= datetime.fromisoformat(c["ends_at"])
                    and (not c["eligible_residence_countries"] or lead["location"]["country"] in c["eligible_residence_countries"])):
                    discount = base * c["value"] / 100 if c["discount_type"] == "percentage" else Decimal(c["value"])
                    eligible.append({"code": c["code"], "discount_usd": float(discount)})
            selected = next((c for c in eligible if c["code"] == code), {})
            check(not code or selected, 422, "CAMPAIGN_NOT_ELIGIBLE")
            qid = uid("quote")
            q = dict(quote_id=qid, lead_id=lead["id"], tier_id=tier["id"], quantity=qty, campaign_code=code,
                     base_price_usd=float(base), discount_usd=selected.get("discount_usd", 0),
                     combinable=False, valid_as_of=self.now.date().isoformat(),
                     final_price_usd=float(base) - selected.get("discount_usd", 0), business_version=d["version"],
                     eligible_campaigns=eligible, state="offered", expires_at=(self.now + timedelta(days=1)).isoformat())
            d["quotes"][qid] = q
            self.event("quote.created", lead["id"], quote_id=qid)
            return 200, q
        if path == "messages":
            check(lead and "to" not in b, 422, "VALIDATION_ERROR")
            channel = b["channel"]
            self.permit(lead, channel)
            mid = uid("msg")
            tid = b.get("thread_id") or uid("thread")
            msg = dict(message_id=mid, thread_id=tid, lead_id=lead["id"], channel=channel, status="queued")
            d["messages"][mid] = {**msg, "text": b["text"], "direction": "outbound", "sender": "team_agent"}
            if b.get("in_reply_to"):
                d["messages"][mid]["in_reply_to"] = b["in_reply_to"]
            self.event("message.queued", lead["id"], message_id=mid, channel=channel, thread_id=tid)
            self.event("message.delivered", lead["id"], message_id=mid, channel=channel, thread_id=tid)
            d["messages"][mid]["status"] = "delivered"
            reply = self.email_reply if channel == "email" else self.wa_reply
            if reply:
                inbound = dict(message_id=uid("msg"), text=reply, direction="inbound", in_reply_to=mid,
                               sender="synthetic_customer_ai")
                self.event("message.received", lead["id"], channel=channel, thread_id=tid, message=inbound)
            return 202, msg
        if path == "dev/customer-approval":
            q = d["quotes"].get(b["quote_id"])
            check(lead and q and q["lead_id"] == lead["id"], 422, "VALIDATION_ERROR")
            aid = uid("approval")
            d["approvals"][aid] = b.copy()
            return 201, {"approval_id": aid, "source": "dev_helper"}
        if path in {"ticket-holds", "orders/confirm"}:
            q = d["quotes"].get(b["quote_id"])
            check(q, 404, "QUOTE_NOT_FOUND")
            lid = q["lead_id"]
            tier = next(t for t in self.seed["tiers"] if t["id"] == q["tier_id"])
            self.check_eligibility(lid, tier)
            check(self.now < datetime.fromisoformat(q["expires_at"]) and q["business_version"] == d["version"], 409, "QUOTE_STALE")
            if path == "ticket-holds":
                check(not any(o["quote_id"] == q["quote_id"] for o in d["orders"].values()), 409, "QUOTE_STALE")
                for h in d["holds"].values():
                    if h["quote_id"] == q["quote_id"] and h["state"] == "active" and datetime.fromisoformat(h["expires_at"]) > self.now:
                        return 200, h
                available = self.inventory(tier)["available"]
                check(available >= q["quantity"], 409, "TIER_SOLD_OUT")
                hid = uid("hold")
                h = dict(hold_id=hid, quote_id=q["quote_id"], tier_id=q["tier_id"], quantity=q["quantity"],
                         state="active", availability_after=available - q["quantity"],
                         expires_at=(self.now + timedelta(minutes=15)).isoformat())
                d["holds"][hid] = h
                self.event("ticket_hold.created", lid, hold_id=hid)
                return 201, h
            hold = d["holds"].get(b["hold_id"])
            check(hold and hold["quote_id"] == q["quote_id"], 404, "HOLD_NOT_FOUND")
            check(any(a == {"lead_id": lid, "quote_id": q["quote_id"]} and (not b.get("approval_id") or aid == b["approval_id"])
                      for aid, a in d["approvals"].items()), 422, "GUEST_CONFIRMATION_MISSING")
            for order in d["orders"].values():
                if order["hold_id"] == b["hold_id"]:
                    return 200, order
            check(hold["state"] == "active" and self.now < datetime.fromisoformat(hold["expires_at"]), 409, "HOLD_EXPIRED")
            oid = uid("order")
            state = "pending_approval" if tier["requires_approval"] else "confirmed_mock"
            order = dict(order_id=oid, lead_id=lid, tier_id=q["tier_id"], quantity=q["quantity"], hold_id=b["hold_id"],
                         quote_id=q["quote_id"], state=state, payment_status="not_charged", amount_usd=q["final_price_usd"])
            d["orders"][oid] = order
            hold["state"] = "consumed"
            if state == "confirmed_mock":
                d["leads"][lid]["deal_stage"] = "booked"
                d["leads"][lid]["version"] += 1
                self.event("order.confirmed_mock", lid, order_id=oid)
            return 201, order
        if method == "DELETE" and path.startswith("ticket-holds/"):
            hold = d["holds"].get(path.split("/")[1])
            check(hold and hold["state"] == "active", 409, "HOLD_NOT_ACTIVE")
            hold["state"] = "released"
            return 200, hold
        if method == "PATCH" and path.startswith("leads/"):
            lead = d["leads"][path.split("/")[1]]
            check(set(b) <= {"notes", "next_action", "deal_stage", "key_objection", "preferred_language", "budget_usd"},
                  403, "FIELD_NOT_WRITABLE")
            check(headers.get("If-Match", f'"{lead["version"]}"') == f'"{lead["version"]}"', 412, "PRECONDITION_FAILED")
            if "deal_stage" in b:
                stages = ["new", "contacted", "interested", "qualified", "proposal_sent", "not_interested"]
                check(lead["deal_stage"] in stages and b["deal_stage"] in stages
                      and stages.index(b["deal_stage"]) >= stages.index(lead["deal_stage"]),
                      422, "VALIDATION_ERROR")
            lead.update(b)
            lead["version"] += 1
            self.event("lead.updated", lead["id"])
            return 200, lead
        if path == "activities":
            check(lead and b.get("type") in {"call_summary", "touchpoint", "follow_up_task"}
                  and 0 < len(b.get("summary", "")) <= 4000, 422, "VALIDATION_ERROR")
            activity = {**b, "activity_id": uid("act")}
            d["activities"].append(activity)
            d.setdefault("timeline_activities", []).append((len(d["events"]), d["now"], activity))
            return 201, activity
        raise Fault(404, "NOT_FOUND")
