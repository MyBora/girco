"""One resumable Founder journey. Each stage commits after the sandbox accepts it."""
import asyncio
from datetime import datetime, timezone

from agent.adapters.sandbox import SandboxError
from agent.core.acceptance import explicit_yes, opt_out
from agent.core.channels import message
from agent.core.compliance import Blocked, Context, channel_allowed, path_id, require
from agent.core.models import Lead, Quote
from agent.core.offers import campaign_for_founder
from agent.runtime.event_loop import collect, inbound


def run_id(run):
    return path_id(run.get("run_id") or run.get("id"))


async def pages(api, route, **params):
    cursor = None
    rows = []
    while True:
        page = await api.read(route, cursor=cursor, **params)
        if isinstance(page, list):
            return page
        rows.extend(page["data"])
        if not page.get("has_more"):
            return rows
        new = page.get("next_cursor")
        require(new and new != cursor, "Invalid list cursor")
        cursor = new


async def bootstrap(api, expected_run=None):
    me = await api.read("me")
    run = await api.read("runs/current")
    current = run_id(run)
    require(expected_run is None or expected_run == current, "Active run changed")
    require(me.get("run_id", current) == current and run["kind"] == "dev", "A current dev run is required")
    api.run = current
    # Capture the server's published facts alongside the run, before any outbound.
    api.knowledge = {"event": await api.read("event"), "policies": await api.read("policies")}
    for name in ("agenda", "faq", "meeting-slots"):
        api.knowledge[name] = await pages(api, name)
    leads = await load_leads(api)
    api.store.remember_bookings(current, await pages(api, "orders"))
    return run, leads, await pages(api, "tickets"), await pages(api, "campaigns")


async def load_leads(api):
    leads = {v["id"]: Lead.model_validate(v) for v in await pages(api, "leads")}
    for lid, lead in leads.items():
        if lead.permissions.opted_out_all:
            api.store.suppress(api.run, lid, "all")
    return leads


class Journey:
    def __init__(self, api, perception, run, lead, tickets, campaigns, helper=False, wait_seconds=30):
        self.api, self.perception = api, perception
        self.campaigns, self.tickets = campaigns, tickets
        self.wait_seconds = wait_seconds
        self.lead_id = lead.id
        s = api.store.state(api.run, lead.id) or dict(stage="start", turns=0, touches=0, dnc=[],
                language=lead.preferred_language, round=0, threads={}, observed=[], known=lead.details or {}, copy_version=2)
        self.ctx = Context(lead, run["kind"], datetime.fromisoformat(run["clock"]["now"]),
                           run["business_version"], s, Quote.model_validate(s["quote"]) if s.get("quote") else None, helper)
        self.s = s
        self.poll_delay = 1

    def save(self, stage, **changes):
        self.s.update(changes, stage=stage)
        self.api.store.save(self.api.run, self.lead_id, self.s, stage)

    def history(self):
        return self.api.store.history(self.api.run, self.lead_id)

    async def refresh(self):
        run = await self.api.read("runs/current")
        require(run_id(run) == self.api.run and run["kind"] == "dev", "Active run changed")
        self.ctx.now = datetime.fromisoformat(run["clock"]["now"])
        self.ctx.version = run["business_version"]
        self.poll_delay = await collect(self.api)
        self.ctx.lead = Lead.model_validate(await self.api.read("leads/" + path_id(self.lead_id)))
        history = self.history()
        dnc = self.api.store.suppressed(self.api.run, self.lead_id)
        if self.ctx.lead.permissions.opted_out_all:
            dnc.add("all")
        self.s["dnc"] = sorted(set(self.s["dnc"]) | dnc)
        for e in history:
            msg = inbound(e)
            if not msg or e["event_id"] in self.s["observed"]:
                continue
            obs = await self.perception.observe(msg["text"], e.get("channel", "email"), self.s["language"], self.s.get("act", ""))
            if obs.suppression != "none":
                self.s["dnc"] = sorted(set(self.s["dnc"]) | {obs.suppression})
            if obs.intent == "decline":
                self.s["terminal"] = "declined"
            if self.s.get("evidence") and e.get("sequence", 0) > self.s.get("accept_seq", 0):
                self.s["accepted_label"] = False
            self.s["observed"].append(e["event_id"])
        self.save(self.s["stage"])

    async def write(self, action, body, intent):
        return await self.api.write(action, body, self.ctx, intent, refresh=self.refresh)

    async def poll_reply(self, channel, msg):
        until = asyncio.get_running_loop().time() + self.wait_seconds
        while True:
            await self.refresh()
            if not channel_allowed(self.ctx, channel) or self.s.get("terminal"):
                return None
            candidates = []
            active_message = None
            for e in self.history():
                if e.get("thread_id") != msg["thread_id"] or e.get("channel") != channel:
                    continue
                # Some event versions omit in_reply_to. Use a sequenced, observed
                # outbound in this exact thread. A later outbound supersedes it.
                if e.get("event_type") == "message.queued":
                    active_message = (e.get("message_id") or (e.get("message") or {}).get("message_id")) if e.get("sequence") is not None else None
                    candidates.clear()
                m = inbound(e)
                referenced = m.get("in_reply_to") or e.get("in_reply_to") or (active_message if e.get("sequence") is not None else None)
                if m and referenced == msg["message_id"]:
                    candidates.append((e, m))
            if candidates:
                return candidates[-1]
            remaining = until - asyncio.get_running_loop().time()
            if remaining <= 0:
                return None
            await asyncio.sleep(min(remaining, self.poll_delay))

    async def voice(self):
        s = self.s
        if s["stage"] == "start":
            result = await self.write("start", {"lead_id": self.lead_id, "mode": "ai_to_ai_voice"}, "session-1")
            self.save("voice", session_id=path_id(result["simulation_id"]), next_turn=result["next"],
                      voice_started=datetime.now(timezone.utc).isoformat())
        while s["stage"] == "voice":
            turn = s["next_turn"]
            obs = await self.perception.observe(turn["text"], "voice", s["language"], s.get("act", ""))
            if obs.language != "mixed":
                s["language"] = obs.language
            suppression = opt_out(turn["text"], "voice") or (obs.suppression if obs.suppression != "none" else None)
            if suppression or obs.intent == "decline":
                self.save("end_voice", after_voice="stopped", disposition="not_interested",
                          dnc=sorted(set(s["dnc"]) | ({suppression} if suppression else set())), terminal="voice declined")
                break
            asked = obs.intent == "offer_requested" or (obs.intent == "accept" and s.get("act") in {"fit", "matching"})
            if asked and obs.channel not in {"none", "whatsapp"}:
                self.save("end_voice", after_voice="stopped", disposition="follow_up_requested",
                          terminal="customer requested a different path")
                break
            if s["turns"] >= 3 or (asked and s["turns"] >= 2):
                self.save("end_voice", after_voice="quote" if asked else "stopped",
                          disposition="follow_up_requested" if asked else "completed", interest=asked, open_issue=not asked)
                break
            act = {"travel": "travel", "matching": "matching"}.get(obs.intent, "fit" if s["turns"] else "open")
            if obs.intent in {"travel", "matching"}:
                s["discussed"] = sorted(set(s.get("discussed", [])) | {obs.intent})
            s["repeat"] = s.get("repeat", 0) + 1 if s.get("act") == act else 0
            s["act"] = act
            try:
                async with asyncio.timeout(20):
                    text = message(act, s["language"], copy_version=s.get("copy_version", 1))
                    result = await self.write("turn", {"text": text}, str(s["turns"] + 1))
            except TimeoutError:
                self.save("stopped", terminal="voice turn timed out; inspect transcript")
                return
            self.save("voice", turns=s["turns"] + 1, next_turn=result["next"])
        if s["stage"] == "end_voice":
            await self.write("end", {"disposition": s["disposition"]}, "session-1")
            self.save("stopped" if s.get("terminal") or "all" in s["dnc"] else s["after_voice"])

    async def quote(self):
        await self.refresh()
        s = self.s
        if not channel_allowed(self.ctx, "whatsapp") or not channel_allowed(self.ctx, "email"):
            self.save("stopped", terminal="requested M1 channels unavailable")
            return
        tier = next((t for t in self.tickets if t["id"] == self.ctx.lead.interested_tier), None)
        require(tier and tier["id"] == "pass_founder", "M1 requires a verified Founder tier")
        s["tier"] = tier["id"]
        s["campaign"] = campaign_for_founder(self.campaigns, self.ctx.lead, self.ctx.now)
        body = {"lead_id": self.lead_id, "tier_id": s["tier"], "quantity": 1}
        if s["campaign"]:
            body["campaign_code"] = s["campaign"]
        try:
            raw = await self.write("quote", body, str(s["round"]))
        except SandboxError as err:
            if err.code != "CAMPAIGN_NOT_ELIGIBLE":
                raise
            body.pop("campaign_code")
            raw = await self.write("quote", body, f'base-{s["round"]}')
        q = Quote.model_validate(raw)
        require(q.lead_id == self.lead_id and q.tier_id == s["tier"] and q.quantity == 1, "Unexpected quote")
        require(q.final_price_usd <= self.ctx.lead.budget_usd, "Quote exceeds stated budget")
        path_id(q.quote_id)
        if q.campaign_code:
            require(q.campaign_code == s["campaign"], "Unknown campaign")
        self.ctx.quote = q
        self.save("email" if s.get("wa") else "whatsapp", quote=q.model_dump(mode="json"))

    async def send(self, channel, act):
        s = self.s
        s["act"] = act
        body = {"lead_id": self.lead_id, "channel": channel,
                "text": message(act, s["language"], self.ctx.quote, s.get("discussed", []), s.get("copy_version", 1))}
        if channel == "email":
            body["subject"] = "Your Istanbul event quote" if s["language"].startswith("en") else "İstanbul etkinliği teklifiniz"
        if channel in s["threads"]:
            body["thread_id"] = s["threads"][channel]
        if s.get("reply_to") and channel == "email":
            body["in_reply_to"] = s["reply_to"]
        result = await self.write("message", body, f'{channel}-{s["round"]}-{act}')
        path_id(result["message_id"])
        s["threads"][channel] = path_id(result["thread_id"])
        s["touches"] += 1
        return result

    async def messaging(self):
        s = self.s
        if s["stage"] == "whatsapp":
            self.save("wa_reply", wa=await self.send("whatsapp", "follow"))
        if s["stage"] == "wa_reply":
            reply = await self.poll_reply("whatsapp", s["wa"])
            if not reply:
                if s.get("terminal") or not channel_allowed(self.ctx, "whatsapp"):
                    self.save("stopped", terminal=s.get("terminal") or "WhatsApp suppressed")
                return
            _, msg = reply
            obs = await self.perception.observe(msg["text"], "whatsapp", s["language"], "follow")
            if obs.intent not in {"channel", "offer_requested"} or obs.channel != "email":
                self.save("stopped", terminal="email follow-up not requested")
                return
            self.save("email", language=s["language"] if obs.language == "mixed" else obs.language)
        if s["stage"] == "email":
            self.save("accept", email=await self.send("email", "offer"), asked_quote=self.ctx.quote.quote_id)
        if s["stage"] == "accept":
            reply = await self.poll_reply("email", s["email"])
            if not reply:
                if s.get("terminal") or not channel_allowed(self.ctx, "email"):
                    self.save("stopped", terminal=s.get("terminal") or "email suppressed")
                return
            event, msg = reply
            obs = await self.perception.observe(msg["text"], "email", s["language"], "confirm_order")
            if obs.intent != "accept" or not explicit_yes(msg["text"]):
                if s.get("reconfirmed") or s["touches"] >= 3 or obs.intent == "decline" or s.get("terminal"):
                    self.save("stopped", terminal="no unconditional approval")
                    return
                s["reply_to"] = path_id(msg["message_id"])
                self.save("accept", reconfirmed=True, email=await self.send("email", "clarify"))
                return
            self.save("approval", accept_quote=s["asked_quote"], answer=msg["text"], accepted_label=True,
                      accept_seq=event.get("sequence", 0), evidence=path_id(msg["message_id"]))

    async def recover_order(self):
        for order in await pages(self.api, "orders", lead_id=self.lead_id):
            if (order.get("lead_id") == self.lead_id and order.get("quote_id") == self.ctx.quote.quote_id
                and order.get("hold_id") == self.s.get("hold_id") and order.get("state") == "confirmed_mock"):
                return order
        return None

    async def checkout(self):
        s = self.s
        qid = self.ctx.quote.quote_id
        if s["stage"] == "approval":
            await self.refresh()
            aid = None
            for e in self.history():
                detail = e.get("payload") or e
                if detail.get("quote_id") == qid and detail.get("approval_id"):
                    aid = detail["approval_id"]
            if not aid and self.ctx.dev_helper:
                result = await self.write("approval", {"lead_id": self.lead_id, "quote_id": qid}, qid + "-" + s["evidence"])
                aid = result.get("approval_id") or result.get("id")
            if not aid:
                return
            self.save("hold", approval_id=path_id(aid))
        if s["stage"] == "hold":
            hold = await self.write("hold", {"quote_id": qid}, qid + "-" + str(s.get("hold_attempt", 0)))
            self.save("confirm", hold_id=path_id(hold["hold_id"]), hold_expires=hold["expires_at"])
        if s["stage"] == "confirm":
            try:
                order = await self.write("confirm", {"quote_id": qid, "hold_id": s["hold_id"],
                                         "approval_id": s["approval_id"]}, s["hold_id"])
            except Blocked:
                if self.ctx.lead.deal_stage != "booked" and not self.api.store.booking_observed(self.api.run, self.lead_id):
                    raise
                order = await self.recover_order()
                if not order:
                    raise
            require(order["state"] == "confirmed_mock" and order["lead_id"] == self.lead_id
                    and order.get("quote_id", qid) == qid and order.get("hold_id", s["hold_id"]) == s["hold_id"]
                    and order["tier_id"] == self.ctx.quote.tier_id and order["quantity"] == self.ctx.quote.quantity
                    and str(order["payment_status"]) == "not_charged", "Unverified order")
            self.save("crm", order_id=path_id(order["order_id"]))
        if s["stage"] == "crm":
            notes = f'M1 | {s["order_id"]} | {qid} | {self.ctx.quote.final_price_usd} USD | evidence={s["evidence"]}'
            for i in range(2):
                try:
                    await self.write("patch", {"notes": notes, "next_action": "Mock order confirmed"}, qid)
                    break
                except SandboxError as err:
                    if i or err.status != 412:
                        raise
                    await self.refresh()
            await self.write("activity", {"lead_id": self.lead_id, "type": "call_summary", "summary": notes}, qid)
            self.save("done")

    async def run(self):
        async with self.api.actor_locks[self.api.run, self.lead_id]:
            saved = self.api.store.state(self.api.run, self.lead_id)
            if saved:
                self.s = self.ctx.state = saved
                self.ctx.quote = Quote.model_validate(saved["quote"]) if saved.get("quote") else None
            self.s["dnc"] = sorted(set(self.s["dnc"]) | self.api.store.suppressed(self.api.run, self.lead_id))
            return await self._advance()

    async def _advance(self):
        s = self.s
        if s["stage"] in {"done", "stopped"}:
            return s
        if s["stage"] == "start" and (self.api.store.booking_observed(self.api.run, self.lead_id)
                                      or self.ctx.lead.segment != "founder" or self.ctx.lead.deal_stage in {"booked", "not_interested"}
                                      or not all(channel_allowed(self.ctx, c) for c in ("voice", "email", "whatsapp"))):
            self.save("stopped", terminal="ineligible for this journey")
            return s
        if s["stage"] in {"start", "voice", "end_voice"}:
            try:
                await self.voice()
            except SandboxError as err:
                if err.code != "SIMULATION_NOT_ACTIVE":
                    raise
                self.save("stopped", terminal="voice session expired; inspect transcript")
                return s
        if s["stage"] == "quote":
            await self.quote()
        try:
            if s["stage"] == "reconfirm":
                self.save("accept", reconfirmed=True, email=await self.send("email", "clarify"))
            if s["stage"] in {"whatsapp", "wa_reply", "email", "accept"}:
                await self.messaging()
                if s["stage"] == "accept" and s.get("reconfirmed"):
                    await self.messaging()
            if s["stage"] in {"approval", "hold", "confirm", "crm"}:
                await self.checkout()
        except (Blocked, SandboxError) as exc:
            code = getattr(exc, "code", "")
            if code == "TIER_SOLD_OUT":
                self.save("stopped", terminal="sold out")
            elif code == "QUOTE_STALE" or (self.ctx.quote and not self.ctx.quote.valid(self.ctx.now, self.ctx.version)
                                             and s["stage"] not in {"crm", "done"}):
                if s["round"] >= 1 or s["touches"] >= 3:
                    self.save("stopped", terminal="expired quote; follow-up limit")
                else:
                    self.save("quote", round=s["round"] + 1, evidence="", accepted_label=False,
                              hold_id=None, approval_id=None, accept_quote=None, asked_quote=None)
                    return await self._advance()
            elif (code == "HOLD_EXPIRED" or str(exc) == "Invalid hold") and s.get("hold_attempt", 0) < 1:
                self.save("hold", hold_attempt=1, hold_id=None)
                return await self._advance()
            elif code == "GUEST_CONFIRMATION_MISSING":
                await self.write("release", {}, s["hold_id"])
                if not s.get("reconfirmed") and s["touches"] < 3:
                    self.save("reconfirm", accepted_label=False, accept_quote=None, approval_id=None,
                              reply_to=s["evidence"], evidence="", hold_attempt=s.get("hold_attempt", 0) + 1)
                    return await self._advance()
                await self.write("activity", {"lead_id": self.lead_id, "type": "follow_up_task",
                                 "due_at": self.ctx.now.isoformat(), "summary": "HUMAN_HANDOFF: approval not recognized"}, "approval-handoff")
                self.save("stopped", terminal="approval not recognized; human review", accepted_label=False)
            else:
                raise
        return s
