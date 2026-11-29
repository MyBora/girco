"""Bounded, resumable dispatch for supported ticket journeys."""
import asyncio
from collections import Counter
from datetime import datetime
from decimal import Decimal
from time import monotonic

from agent.adapters.sandbox import SandboxError
from agent.core.compliance import Blocked, can_start_journey, require
from agent.runtime.actor import Journey, bootstrap, load_leads
from agent.runtime.event_loop import collect


class Worker:
    def __init__(self, api, model, snapshot, helper=False, only_lead=None):
        self.api = api
        self.model = model
        self.helper = helper
        self.run, self.leads, self.tickets, self.campaigns = snapshot
        require(only_lead is None or only_lead in self.leads, "Unknown lead for this run")
        self.only_lead = only_lead
        self.last_sync = monotonic()
        self.poll_delay = 1
        self.crm_seen = 0

    def priority(self, lead, state, new_event):
        stage = state.get("stage", "start")
        buyer_reply = stage == "stopped" and new_event and state.get("terminal") in {
            "no unconditional approval", "email follow-up not requested"}
        if stage == "done" or stage == "stopped" and not buyer_reply:
            return None
        # A lost confirm receipt or post-order CRM write still needs reconciliation.
        if stage in {"confirm", "reconcile_order", "crm", "end_voice", "program_delivery"}:
            return 0
        if lead.deal_stage in {"booked", "not_interested"} or lead.permissions.opted_out_all:
            return None
        if stage == "start" and (lead.next_action or "").casefold().startswith("human handoff:"):
            return None
        dnc = self.api.store.suppressed(self.api.run, lead.id) | set(state.get("dnc", []))
        if "all" in dnc or self.api.store.booking_observed(self.api.run, lead.id):
            return None
        if stage != "start":
            return 0 if new_event else 1
        if can_start_journey(lead, dnc):
            return 2
        return None

    async def sweep(self):
        api = self.api
        run = await api.read("runs/current")
        api.verify_run(run)
        self.poll_delay = await collect(api)
        signals = api.store.wake_signals(api.run)
        changes = api.store.crm_changes(api.run, self.crm_seen)
        if run["business_version"] != self.run["business_version"] or monotonic() - self.last_sync >= 3600:
            snapshot = await bootstrap(api, expected_run=api.run)
            run, self.leads, self.tickets, self.campaigns = snapshot
            self.last_sync = monotonic()
        elif changes:
            # One paginated CRM refresh also discovers newly introduced leads. A
            # suppressed lead never needs an individual read for queue selection.
            self.leads = await load_leads(api)
        if changes:
            self.crm_seen = max(rowid for _, rowid in changes)
        self.run = run
        api.store.clock(api.run, api.environment, run["clock"]["now"])
        now = datetime.fromisoformat(run["clock"]["now"]).timestamp()
        schedule = api.store.schedule(api.run)
        ready = []
        prices = {t["id"]: Decimal(str(t["price_usd"])) for t in self.tickets}
        pending = {row[0] for row in api.store.db.execute(
            "SELECT DISTINCT lead FROM crm_records WHERE run=? AND synced=0", (api.run,))}
        for lid, lead in self.leads.items():
            if self.only_lead is not None and lid != self.only_lead:
                continue
            due, seen = schedule.get(lid, (now, 0))
            signal = signals.get(lid, 0)
            if due > now and signal <= seen and not (lid in pending and due == float("inf")):
                continue
            state = api.store.state(api.run, lid)
            priority = 0 if lid in pending else self.priority(lead, state, signal > seen)
            if priority is not None:
                # Use the CRM's own tier/goal/budget only to break ties between new leads.
                fit = (priority == 2 and lead.interested_tier in prices and lead.budget_usd is not None
                       and lead.budget_usd >= prices[lead.interested_tier])
                goal = priority == 2 and bool((lead.details or {}).get("primary_goal"))
                ready.append((priority, due, -int(fit), -int(goal), -lead.intent_score, lid, signal))

        result = Counter()
        jobs = iter(sorted(ready))

        async def consume():
            for *_, lid, signal in jobs:
                journey = Journey(api, self.model, run, self.leads[lid], self.tickets, self.campaigns,
                                  self.helper, wait_seconds=0)
                previous_stage = journey.s["stage"]
                waiting_for_reply = False
                try:
                    state = await journey.run()
                    result[state["stage"]] += 1
                    waiting_for_reply = previous_stage == state["stage"] and state["stage"] in {"wa_reply", "accept", "budget_choice", "intro_wait"}
                except Blocked as exc:
                    if str(exc) == "Active run changed":
                        raise
                    journey.save("stopped", terminal=str(exc))
                    result["stopped"] += 1
                except SandboxError as exc:
                    if exc.status in {401, 403} and exc.code not in {"OPTED_OUT", "CHANNEL_CONSENT_REQUIRED"}:
                        raise
                    if exc.status in {0, 412, 429, 500, 502, 503, 504} or exc.code == "IDEMPOTENCY_IN_PROGRESS":
                        result["retry"] += 1
                    else:
                        journey.save("stopped", terminal=exc.code)
                        result["stopped"] += 1
                # Use the pre-dispatch signal. Replies arriving during a dispatch wake
                # the next sweep, even across a crash. No repeated outbound on timeout.
                # Written replies are read from the durable event stream. Only park after a successful
                # dispatch. Approvals, uncertain writes and CRM sync still need timed reconciliation.
                park = (waiting_for_reply or journey.s["stage"] in {"done", "stopped"}) and not api.store.pending_crm(api.run, lid)
                due = float("inf") if park else now + 60
                api.store.defer(api.run, lid, due, signal)

        tasks = [asyncio.create_task(consume()) for _ in range(min(api.limiter.limit, len(ready)))]
        try:
            await asyncio.gather(*tasks)
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        return {"dispatched": len(ready), "stages": dict(result)}

    async def watch(self, report=None):
        delay = 1
        first = True
        while True:
            try:
                result = await self.sweep()
            except SandboxError as exc:
                if exc.status not in {0, 429, 500, 502, 503, 504}:
                    raise
                if report:
                    report({"retry_after_seconds": delay, "status": exc.status})
                await self.api.sleep(delay)
                delay = min(60, delay * 2)
            else:
                delay = 1
                if report and (first or result["dispatched"]):
                    report(result)
                first = False
                await self.api.sleep(max(1, self.poll_delay))
