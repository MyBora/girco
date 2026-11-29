from datetime import datetime, timedelta

from agent.core.acceptance import opt_out

KNOWN = {"simulation.started", "simulation.turn", "simulation.completed", "message.queued",
         "message.delivered", "message.received", "message.failed", "quote.created", "ticket_hold.created",
         "ticket_hold.expired", "order.confirmed_mock", "order.cancelled", "lead.updated", "persona.selected",
         "eligibility.approved", "eligibility.rejected", "matchmaking.approved", "matchmaking.rejected",
         "customer.approval_recorded", "consent.revoked"}


async def collect(api):
    # Cursors are opaque. Never let a slower reader commit an earlier cursor.
    async with api.event_lock:
        return await _drain(api)


async def _drain(api):
    cursor = api.store.cursor(api.run)
    visited = {cursor}
    while True:
        page = await api.read("events", after=cursor, limit=200)
        next_cursor = page.get("next_cursor") or cursor
        if page["has_more"] and next_cursor in visited:
            raise ValueError("Non-advancing event cursor")
        api.store.ingest(api.run, page["data"], next_cursor, KNOWN)
        if not page["has_more"]:
            return max(0.005, page.get("poll_after_ms", 1000) / 1000)
        visited.add(next_cursor)
        cursor = next_cursor


def unusable_message(event):
    # Keep an ordering barrier, so an older "yes" cannot become current again.
    # If a withdrawal is readable but its routing conflicts, close all channels.
    stop = False
    for item in (event, event.get("payload")):
        if isinstance(item, dict):
            for candidate in (item, item.get("message")):
                if isinstance(candidate, dict) and isinstance(candidate.get("text"), str):
                    stop = stop or bool(opt_out(candidate["text"], "all"))
    return {**event, "invalid_message": True, "unrouted_withdrawal": stop, "payload": {}, "message": {},
            "message_id": None, "thread_id": None, "channel": None}


def message_event(event):
    payload = event.get("payload") or {}
    if not event["event_type"].startswith("message."):
        return event
    if not isinstance(payload, dict):
        return unusable_message(event)
    fields = {k: payload[k] for k in ("message_id", "channel", "thread_id", "in_reply_to", "sender", "direction")
              if k in payload}
    for key in ("sender", "direction"):
        if key in fields and event.get(key) is not None and event[key] != fields[key]:
            fields[key] = "conflicting"
    if any(event.get(k) is not None and event[k] != fields[k]
           for k in ("message_id", "channel", "thread_id", "in_reply_to") if k in fields):
        return unusable_message(event)
    if event["event_type"] == "message.received" and not event.get("message"):
        if payload.get("message"):
            fields["message"] = payload["message"]
        elif payload.get("message_id") and "text" in payload:
            fields["message"] = payload
    result = {**event, **fields}
    msg = result.get("message")
    if result["event_type"] == "message.received" and msg is not None and (
            not isinstance(msg, dict) or not isinstance(msg.get("text"), str) or not msg["text"].strip()
            or any(msg.get(k) is not None and result.get(k) is not None and msg[k] != result[k]
                   for k in ("lead_id", "message_id", "channel", "thread_id", "in_reply_to"))):
        return unusable_message(event)
    return result


def inbound(event):
    msg = event.get("message") or event.get("payload", {}).get("message", {})
    if isinstance(msg, dict) and event.get("event_type") == "message.received" and msg.get("direction", "inbound") == "inbound":
        return msg
    return {}


def customer_inbound(event):
    msg = inbound(event)
    roles = [s for s in (msg.get("sender"), event.get("sender")) if s is not None]
    directions = [d for d in (msg.get("direction"), event.get("direction")) if d is not None]
    if (msg and roles and directions and all(role == "synthetic_customer_ai" for role in roles)
            and all(direction == "inbound" for direction in directions)):
        return msg
    return {}


def outbound_id(event):
    return event.get("message_id") or (event.get("message") or {}).get("message_id")


def reply_on_other_channel(history, prompt):
    """Only wake a waiting offer for fresh customer input received after that offer was sent."""
    latest = next(((e, m) for e in reversed(history) if (m := customer_inbound(e))), None)
    if not latest:
        return None
    event, msg = latest
    channel = event.get("channel")
    if (channel not in {"email", "whatsapp"} or channel == prompt.get("channel", "email")
            or not event.get("thread_id") or type(event.get("sequence")) is not int):
        return None
    sent_before_reply = any(e.get("event_type") == "message.queued" and outbound_id(e) == prompt["message_id"]
                            and e.get("channel") == prompt.get("channel", "email") and e.get("thread_id") == prompt["thread_id"]
                            and type(e.get("sequence")) is int and e["sequence"] < event["sequence"] for e in history)
    if sent_before_reply and current_customer_answer(history, msg.get("message_id")):
        return latest
    return None


def current_customer_answer(history, message_id, prompt=None):
    """A positive answer must still be the latest unambiguous customer input across channels."""
    if not message_id:
        return False
    # An unverified received event can revoke confidence in older evidence, but
    # can never establish consent. Keep it when checking ordering and duplicates.
    replies = [(event, inbound(event)) for event in history if event.get("event_type") == "message.received"]
    selected = [(e, m) for e, m in replies if m.get("message_id") == message_id]
    if not selected or not all(customer_inbound(e) for e, _ in selected):
        return False
    event, answer = selected[-1]
    if (any(m != answer or any(e.get(k) != event.get(k) for k in ("channel", "thread_id", "in_reply_to"))
            for e, m in selected)
            or any(answer.get(k) and answer[k] != event.get(k) for k in ("channel", "thread_id"))):
        return False
    if prompt is not None:
        outgoing = prompt.get("message_id")
        thread = prompt.get("thread_id")
        channel = prompt.get("channel", "email")
        if (not outgoing or not thread or channel not in {"email", "whatsapp"}
                or event.get("thread_id") != thread or event.get("channel") != channel):
            return False
        refs = {v for v in (answer.get("in_reply_to"), event.get("in_reply_to")) if v}
        queued = [e for e in history if e.get("thread_id") == thread and e.get("channel") == channel
                  and e.get("event_type") == "message.queued"]
        if refs and refs != {outgoing}:
            return False
        if queued:
            if outbound_id(queued[-1]) != outgoing:
                # Only an explicit reply to the offer can cross a known, informational
                # answer in the same thread. A new closing question always supersedes it.
                facts = {r["message_id"] for r in prompt.get("fact_replies", ())
                         if r["channel"] == channel and r["thread_id"] == thread}
                ids = [outbound_id(e) for e in queued]
                if (refs != {outgoing} or outgoing not in ids or not facts
                        or type(event.get("sequence")) is not int or any(type(e.get("sequence")) is not int for e in queued)
                        or any(mid not in facts for mid in ids[ids.index(outgoing) + 1:])):
                    return False
            ordered = type(event.get("sequence")) is int and type(queued[-1].get("sequence")) is int
            if (ordered and event["sequence"] <= queued[-1]["sequence"]) or (not ordered and not refs):
                return False
        elif not refs:
            return False
    seq = event.get("sequence")
    return all(m.get("message_id") == message_id or
               (type(seq) is int and type(e.get("sequence")) is int and e["sequence"] < seq)
               for e, m in replies)


def recent_customer_reply(history, message_id, now):
    times = [e.get("occurred_at") for e in history if customer_inbound(e).get("message_id") == message_id]
    try:
        return bool(times) and all(timedelta(0) <= now - datetime.fromisoformat(at) < timedelta(days=1)
                                   for at in times)
    except (TypeError, ValueError, OverflowError):
        return False


def suppressions(history):
    blocked = set()
    for e in history:
        if e.get("unrouted_withdrawal"):
            blocked.add("all")
            continue
        if e.get("event_type") == "consent.revoked":
            payload = e.get("payload")
            fields = (e, payload) if isinstance(payload, dict) else (e,)
            scopes = [item[key] for item in fields for key in ("channel", "scope") if key in item]
            if scopes and all(ch == scopes[0] and ch in ("voice", "email", "whatsapp") for ch in scopes):
                blocked.add(scopes[0])
            else:
                blocked.add("all")
            continue
        msg = inbound(e)
        if msg:
            scope = opt_out(msg.get("text", ""), e.get("channel") or msg.get("channel") or "all")
            if scope:
                blocked.add(scope)
    return blocked
