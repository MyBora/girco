from agent.core.acceptance import opt_out

KNOWN = {"simulation.started", "simulation.turn", "simulation.completed", "message.queued",
         "message.delivered", "message.received", "message.failed", "quote.created", "ticket_hold.created",
         "ticket_hold.expired", "order.confirmed_mock", "lead.updated", "persona.selected"}


async def collect(api):
    cursor = api.store.cursor(api.run)
    while True:
        page = await api.read("events", after=cursor, limit=200)
        next_cursor = page.get("next_cursor") or cursor
        api.store.ingest(api.run, page["data"], next_cursor, KNOWN)
        if not page["has_more"]:
            return max(0.005, page.get("poll_after_ms", 1000) / 1000)
        if cursor == next_cursor:
            raise ValueError("Non-advancing event cursor")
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
            scope = opt_out(msg.get("text", ""), e.get("channel", "all"))
            if scope:
                blocked.add(scope)
    return blocked
