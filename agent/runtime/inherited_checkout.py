"""Read server-side checkout evidence when a new worker has no journey checkpoint."""
from datetime import datetime

from agent.adapters.sandbox import SandboxError, pages
from agent.core.acceptance import explicit_yes
from agent.core.channels import journey_message
from agent.core.compliance import Blocked, channel_allowed, path_id
from agent.core.models import Quote, TicketHold
from agent.core.offers import REVIEW_TIERS
from agent.runtime.event_loop import current_customer_answer, customer_inbound, outbound_id, recent_customer_reply


class CheckoutLocated(Exception):
    """The planned first contact was superseded by an existing checkout."""


async def checkout_snapshot(journey):
    api, lid = journey.api, journey.lead_id
    snapshot = await api.read("runs/" + api.run + "/state")
    api.verify_run(snapshot["run"])
    groups = ("holds", "quotes", "orders")
    if all((snapshot.get(k) or {}).get("truncated") is False for k in groups):
        return snapshot

    # The run view caps each ledger at 200. For a large run, resolve the
    # customer's timeline references against the current resource endpoints.
    timeline = await pages(api, "leads/" + path_id(lid) + "/timeline")
    original = dict(snapshot)
    for group, kind, id_field, route in (("quotes", "quote", "quote_id", "quotes"),
                                         ("holds", "hold", "hold_id", "ticket-holds")):
        ledger = original.get(group) or {}
        if ledger.get("truncated") is False:
            continue
        ids = {row.get("id") for row in timeline if row.get("kind") == kind}
        ids.update(row.get(id_field) for row in ledger.get("items", ()) if row.get("lead_id") == lid)
        if group == "holds":
            ids.update((ev.get("payload") or {}).get(id_field) or ev.get(id_field) for ev in journey.history()
                       if ev.get("event_type") == "ticket_hold.created")
        rows = []
        for rid in ids:
            try:
                path_id(rid)
            except Blocked:
                return original
            try:
                row = await api.read(route + "/" + rid)
            except SandboxError as err:
                if err.status == 404:
                    return original
                raise
            if row.get(id_field) != rid or row.get("lead_id", lid if kind == "hold" else None) != lid:
                return original
            rows.append(row)
        snapshot[group] = {"items": rows, "truncated": False}
    if (original.get("orders") or {}).get("truncated") is not False:
        orders = await pages(api, "orders", lead_id=lid)
        if any(row.get("lead_id") != lid for row in orders):
            return original
        snapshot["orders"] = {"items": orders, "truncated": False}
    return snapshot


def index_holds(snapshot, now, *, include_history=False):
    holds = snapshot.get("holds") or {}
    owners = {q.get("quote_id"): q.get("lead_id") for q in (snapshot.get("quotes") or {}).get("items", ())}
    by_lead = {}
    incomplete = holds.get("truncated") is not False
    for row in holds.get("items", ()):
        if not include_history:
            if row.get("state") != "active":
                continue
            try:
                if datetime.fromisoformat(row["expires_at"]) <= now:
                    continue
            except (KeyError, TypeError, ValueError):
                pass  # An uncertain expiry cannot establish that the seat is free.
        leads = {row.get("lead_id"), owners.get(row.get("quote_id"))} - {None}
        if not leads:
            incomplete = True
        for lid in leads:
            by_lead.setdefault(lid, set()).add(row.get("hold_id"))
    return by_lead, incomplete


async def inherited_start(journey):
    """Return True when an existing hold takes precedence over a new sales journey."""
    api, lid = journey.api, journey.lead_id
    by_lead, incomplete = api.initial_holds
    candidates = set(by_lead.get(lid, ()))
    for e in journey.history():
        if e.get("event_type") == "ticket_hold.created":
            candidates.add((e.get("payload") or {}).get("hold_id") or e.get("hold_id"))
    if incomplete and not candidates:
        for row in await pages(api, "leads/" + lid + "/timeline"):
            if row.get("kind") == "hold":
                candidates.add(row.get("id"))
    if not candidates:
        return False

    # A prior hold establishes a checkout history even when it has since expired.
    snapshot = await checkout_snapshot(journey)
    now = datetime.fromisoformat(snapshot["as_of"])
    active, partial = index_holds(snapshot, now)
    ids = active.get(lid, set())
    if any(r.get("lead_id") == lid and r.get("state") != "cancelled"
           for r in (snapshot.get("orders") or {}).get("items", ())):
        journey.save("stopped", terminal="existing server order")
        return True
    if len(ids) == 1 and not partial:
        hid, = ids
        if hid and (order := await confirmed_intent(journey, snapshot, hid, now)):
            journey.ctx.quote = Quote.model_validate(order["quote"])
            journey.save("confirm", inherited_hold=True, **order)
            return True
    journey.review_inherited()
    return True


async def confirmed_intent(journey, snapshot, hid, now):
    """Require one current quote and hold, a delivered priced ask and its approved customer reply."""
    lid, ctx, history = journey.lead_id, journey.ctx, journey.history()
    if any((snapshot.get(k) or {}).get("truncated") is not False for k in ("holds", "quotes", "orders")):
        return None
    if (journey.s.get("handoff") or journey.s.get("terminal") or ctx.lead.deal_stage in {"booked", "not_interested"} or
            any(r.get("lead_id") == lid for r in snapshot["orders"]["items"])):
        return None
    active, incomplete = index_holds(snapshot, now)
    if incomplete or active.get(lid) != {hid}:
        return None
    rows = [r for r in snapshot["holds"]["items"] if r.get("hold_id") == hid]
    if len(rows) != 1 or rows[0].get("lead_id", lid) != lid:
        return None
    try:
        hold = TicketHold.model_validate(rows[0])
        quotes = [Quote.model_validate(q) for q in snapshot["quotes"]["items"] if q.get("lead_id") == lid]
        valid = [q for q in quotes if q.valid(now, ctx.version)]
    except (TypeError, ValueError):
        return None
    if len(valid) != 1:
        return None
    q, = valid
    if (q.quote_id != hold.quote_id or q.quantity != hold.quantity or q.tier_id != hold.tier_id
            or q.tier_id != ctx.lead.interested_tier):
        return None

    pair = next(((e, m) for e in reversed(history) if (m := customer_inbound(e))), None)
    if not pair:
        return None
    e, m = pair
    mid, parent = m.get("message_id"), m.get("in_reply_to") or e.get("in_reply_to")
    channel, thread, seq = e.get("channel"), e.get("thread_id"), e.get("sequence")
    prompt = dict(channel=channel, thread_id=thread, message_id=parent, quote_id=q.quote_id)
    if (not parent or not mid or type(seq) is not int or not channel_allowed(ctx, channel)
            or not explicit_yes(m["text"], quantity=q.quantity) or not recent_customer_reply(history, mid, now)
            or not current_customer_answer(history, mid, prompt)):
        return None
    receipts = set()
    for pos, event in enumerate(history):
        if event.get("event_type") != "customer.approval_recorded":
            continue
        data = event.get("payload") or event
        # Hosted message approvals can omit message_id. Only use that shape
        # when the immediately preceding event for this lead is the exact reply.
        linked = data.get("message_id") == mid
        if "message_id" not in data and data.get("source") == "message" and pos > 0:
            linked = history[pos - 1]["event_id"] == e["event_id"] and event.get("sequence") == seq + 1
        if (type(event.get("sequence")) is int and event["sequence"] > seq
                and data.get("source", "message") == "message" and data.get("quote_id") == q.quote_id and linked
                and data.get("lead_id", lid) == lid and data.get("kind", "purchase") in {"purchase", "customer_approval"}
                and all(event.get(k, data.get(k)) == data.get(k) for k in ("quote_id", "message_id", "approval_id"))
                and isinstance(data.get("approval_id"), str) and data["approval_id"]):
            receipts.add(data["approval_id"])
    if len(receipts) != 1 or not any(ev.get("event_type") == "message.queued" and outbound_id(ev) == parent
            and ev.get("thread_id") == thread and ev.get("channel") == channel
            and type(ev.get("sequence")) is int and ev["sequence"] < seq for ev in history):
        return None
    aid, = receipts
    try:
        path_id(aid)
        path_id(mid)
        sent = await journey.api.read("messages/" + path_id(parent))
    except Blocked as err:
        if str(err) == "Invalid resource ID":
            return None
        raise
    except SandboxError as err:
        if err.status == 404:
            return None
        raise
    if (sent.get("message_id") != parent or sent.get("channel") != channel or sent.get("thread_id") != thread
            or sent.get("lead_id") != lid or sent.get("direction") != "outbound" or sent.get("sender", "team_agent") != "team_agent"
            or sent.get("status") not in {"delivered", "read"} or not matches_priced_ask(sent.get("text"), q)):
        return None
    eligibility = {}
    if q.tier_id in REVIEW_TIERS:
        requests = [r for r in await pages(journey.api, "eligibility-requests", lead_id=lid)
                    if r.get("lead_id") == lid and r.get("kind") == "eligibility" and r.get("tier_id") == q.tier_id]
        if len(requests) != 1 or requests[0].get("state") != "approved" or not requests[0].get("request_id"):
            return None
        eligibility = dict(eligibility=requests[0], eligibility_id=requests[0]["request_id"])
    return dict(**eligibility, quote=q.model_dump(mode="json"), tier=q.tier_id, quantity=q.quantity, hold_id=hid,
                hold_expires=hold.expires_at.isoformat(), asked_quote=q.quote_id, accept_quote=q.quote_id,
                approval_id=aid, closing_channel=channel, accepted_label=True, evidence=mid,
                answer=m["text"], accept_seq=seq, **{"wa_offer" if channel == "whatsapp" else "email": prompt})


def matches_priced_ask(text, quote):
    for lang in ("en", "tr"):
        for version in (4, 1):
            state = dict(language=lang, tier=quote.tier_id, copy_version=version)
            if text == journey_message("clarify", state, quote):
                return True
            for recap in ((), ("matching",), ("travel",), ("matching", "travel")):
                if text == journey_message("offer", {**state, "discussed": recap}, quote):
                    return True
    return False
