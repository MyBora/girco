from agent.core.acceptance import opt_out

KNOWN = {"simulation.started", "simulation.turn", "simulation.completed", "message.queued",
         "message.delivered", "message.received", "message.failed", "quote.created", "ticket_hold.created",
         "ticket_hold.expired", "order.confirmed_mock", "order.cancelled", "lead.updated", "persona.selected",
         "eligibility.approved", "eligibility.rejected", "matchmaking.approved", "matchmaking.rejected"}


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


def inbound(event):
    msg = event.get("message") or event.get("payload", {}).get("message", {})
    if event.get("event_type") == "message.received" and msg.get("direction", "inbound") == "inbound":
        return msg
    return {}


def suppressions(history):
    blocked = set()
    for e in history:
        msg = inbound(e)
        if msg:
            scope = opt_out(msg.get("text", ""), e.get("channel") or msg.get("channel") or "all")
            if scope:
                blocked.add(scope)
    return blocked
