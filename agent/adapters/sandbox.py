import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import math
import random
from collections import defaultdict

import httpx

from agent.config import SANDBOX
from agent.core.channels import closing_prompt
from agent.core.acceptance import accepts_quote_invitation, explicit_quote_request, requests_email_details
from agent.core.compliance import SupersededAnswer, SupersededQuantity, authorize, authorize_evaluation, path_id, require
from agent.core.idempotency import key
from agent.core.privacy import redact_fields
from agent.runtime.limiter import AdaptiveLimiter
from agent.runtime.event_loop import current_customer_answer, customer_inbound, recent_customer_reply


class SandboxError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code
        self.uncertain = False
        super().__init__(f"Sandbox HTTP {status}: {code}")


async def pages(api, route, **params):
    cursor = None
    seen = set()
    rows = []
    while True:
        page = await api.read(route, cursor=cursor, **params)
        if isinstance(page, list):
            return page
        rows.extend(page["data"])
        if not page.get("has_more"):
            return rows
        new = page.get("next_cursor")
        require(new and new not in seen, "Invalid list cursor")
        seen.add(new)
        cursor = new


# A new writable endpoint must declare its purpose and pass core.compliance.
WRITES = {"start": ("POST", "simulations/start"), "turn": ("POST", "simulations/{session}/turns"),
          "booking_check": ("POST", "messages"),
          "booking_email": ("POST", "messages"),
          "end": ("POST", "simulations/{session}/end"), "quote": ("POST", "quotes"),
          "eligibility": ("POST", "eligibility-requests"),
          "message": ("POST", "messages"), "approval": ("POST", "dev/customer-approval"),
          "hold": ("POST", "ticket-holds"), "confirm": ("POST", "orders/confirm"),
          "release": ("DELETE", "ticket-holds/{hold}"),
          "patch": ("PATCH", "leads/{lead}"), "activity": ("POST", "activities")}
READS = {"me", "runs/current", "event", "tickets", "campaigns", "leads", "events", "orders",
         "policies", "agenda", "faq", "meeting-slots", "scenarios", "eligibility-requests"}


def delay(response, attempt):
    raw = response.headers.get("Retry-After") if response is not None else None
    if raw:
        try:
            seconds = float(raw)
            if math.isfinite(seconds):
                return max(0, seconds)
        except ValueError:
            try:
                return max(0, (parsedate_to_datetime(raw) - datetime.now(timezone.utc)).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    return min(8, 0.2 * 2**attempt) + random.uniform(0, 0.1)


class Sandbox:
    def __init__(self, api_key, store, *, transport=None, sleep=asyncio.sleep, expected_kind="dev", travel_pilot=False):
        require(expected_kind in {"dev", "hidden"}, "Unsupported run kind")
        self.expected_kind = expected_kind
        self._http = httpx.AsyncClient(base_url=SANDBOX + "/", transport=transport, timeout=10,
                                       trust_env=False, follow_redirects=False,
                                       headers={"Authorization": "Bearer " + api_key})
        self.store = store
        self.limiter = AdaptiveLimiter()
        self.event_lock = asyncio.Lock()
        self.actor_locks = defaultdict(asyncio.Lock)
        self.sleep = sleep
        self.run = None
        self.etags = {}
        self.last_request_id = None
        self.environment = "mock" if transport is not None else expected_kind
        self.travel_pilot = expected_kind == "dev" and (self.environment == "mock" or travel_pilot)

    def verify_run(self, run):
        current = path_id(run.get("run_id") or run.get("id"))
        require(run.get("kind") == self.expected_kind and self.run in (None, current), "Active run changed")
        return current

    async def close(self):
        await self._http.aclose()

    async def _request(self, method, path, *, refresh=None, before=None, **kwargs):
        require(method == "GET" or (refresh is not None and before is not None), "Every write requires compliance")
        uncertain = False
        for attempt in range(5):
            response = None
            if refresh:
                await refresh()
            async with self.limiter.slot():
                # No await between the final local check and dispatch. Refresh uses GETs and
                # must run outside the slot, otherwise concurrent writers can deadlock it.
                if before:
                    before()
                try:
                    response = await self._http.request(method, path, **kwargs)
                except httpx.TransportError:
                    error = SandboxError(0, "TRANSPORT_ERROR")
                    uncertain = True
                else:
                    self.last_request_id = response.headers.get("X-Request-Id")
                    if response.is_success:
                        self.limiter.observe(response.headers.get("X-RateLimit-Remaining") == "0")
                        if method == "GET" and path.startswith("leads/") and path.count("/") == 1:
                            if "ETag" in response.headers:
                                self.etags[path] = response.headers["ETag"]
                            else:
                                self.etags.pop(path, None)
                        return redact_fields(response.json()) if response.content else {}
                    try:
                        code = response.json()["error"]["code"]
                    except (KeyError, ValueError, TypeError):
                        code = "UNEXPECTED_RESPONSE"
                    error = SandboxError(response.status_code, code)
                    uncertain |= response.status_code >= 500 or code == "IDEMPOTENCY_IN_PROGRESS"
                    error.uncertain = uncertain
                    if response.status_code not in {429, 500, 502, 503, 504} and code != "IDEMPOTENCY_IN_PROGRESS":
                        raise error
            pause = delay(response, attempt)
            self.limiter.observe(True, cooldown=pause if response is not None and response.status_code in {429, 503} else 0)
            if attempt == 4:
                error.uncertain = uncertain
                raise error
            await self.sleep(pause)

    async def read(self, path, **params):
        parts = path.split("/")
        if path not in READS:
            require(len(parts) == 2 and parts[0] in {"leads", "quotes", "orders", "messages", "ticket-holds"}
                    or len(parts) == 3 and parts[0] == "leads" and parts[2] == "timeline"
                    or len(parts) == 3 and parts[0] == "runs" and parts[2] in {"state", "audit"}, "Unknown GET")
            path_id(parts[1])
        data = await self._request("GET", path, params={k: v for k, v in params.items() if v is not None})
        if parts[0] == "leads" and len(parts) <= 2:
            if len(parts) == 2:
                require(data.get("id") == parts[1], "Lead response belongs to another lead")
            rows = (data if isinstance(data, list) else data["data"]) if path == "leads" else [data]
            partial = [row for row in rows if "permissions" not in row or "deal_stage" not in row]
            if partial:
                snapshot = await self.read("runs/" + path_id(self.run) + "/state")
                self.verify_run(snapshot["run"])
                by_id = {row["lead_id"]: row for row in snapshot["leads"]}
                require(len(by_id) == len(snapshot["leads"]), "Ambiguous lead state")
                for row in partial:
                    state = by_id.get(row["id"])
                    # The hosted directory omits revisions. Its run-state row is the source
                    # for all mutable fields. Individual cards must still match their own revision.
                    if path == "leads" and "version" not in row and state:
                        row["version"] = state.get("version")
                    require(state and row.get("version") is not None and row["version"] == state.get("version"),
                            "No matching current lead state")
                    for field in ("deal_stage", "permissions"):
                        require(field in state and (field not in row or row[field] == state[field]),
                                "Conflicting or missing lead state")
                        row[field] = state[field]
                    row["partial_crm"] = True
        return data

    async def write(self, action, body, ctx, intent, *, refresh, if_match=None):
        method, pattern = WRITES[action]
        route = pattern.format(session=path_id(ctx.state.get("session_id") or "unused"), lead=path_id(ctx.lead.id),
                               hold=path_id(ctx.state.get("hold_id") or "unused"))
        idem = key(self.run, ctx.lead.id, action, intent)
        cached = self.store.prepare(idem, method, route, body)
        if cached is not None:
            return cached

        def before():
            require(ctx.run_kind == self.expected_kind, "Active run changed")
            if action == "patch" and self.etags.get(route) != if_match:
                raise SandboxError(412, "PRECONDITION_FAILED")
            ctx.state["dnc"] = sorted(set(ctx.state.get("dnc", [])) | self.store.suppressed(self.run, ctx.lead.id))
            if self.store.booking_observed(self.run, ctx.lead.id):
                ctx.state["booking_observed"] = True
            replay = action == "confirm" and self.store.attempted(idem)
            revision = ctx.state.get("quantity_revision")
            if revision and (action == "quote" or action == "message" and ctx.state.get("act") == "offer"):
                history = self.store.history(self.run, ctx.lead.id)
                source = revision["source"]
                if not current_customer_answer(history, source) or not recent_customer_reply(history, source, ctx.now):
                    if action == "message" and self.store.attempted(idem):
                        raise SandboxError(0, "MESSAGE_RECEIPT_UNKNOWN")
                    raise SupersededQuantity("Customer quantity request no longer current")
            if action == "booking_email":
                source = ctx.state.get("service_source")
                prompt = ctx.state.get("service_prompt")
                history = self.store.history(self.run, ctx.lead.id)
                require(source and prompt and recent_customer_reply(history, source, ctx.now)
                        and current_customer_answer(history, source, prompt)
                        and any(m.get("message_id") == source and requests_email_details(m.get("text", ""))
                                for e in history if (m := customer_inbound(e))), "No current booking email request")
            if action == "booking_check":
                require(not any(e["event_type"] in {"message.queued", "message.received", "simulation.started",
                            "quote.created", "ticket_hold.created", "customer.approval_recorded", "order.confirmed_mock"}
                            for e in self.store.history(self.run, ctx.lead.id)), "Booking already has history")
            if (action == "message" and ctx.state.get("act") == "offer" and body.get("in_reply_to")
                    and ctx.state.get("wa_price_source") == body["in_reply_to"]):
                source = body["in_reply_to"]
                history = self.store.history(self.run, ctx.lead.id)
                attempted = self.store.attempted(idem)
                if (not recent_customer_reply(history, source, ctx.now) or
                        not current_customer_answer(history, source, None if attempted else ctx.state["wa"])):
                    raise SupersededAnswer("Customer price question no longer current")
            if action == "message" and ctx.state.get("act") == "written_intro" and not self.store.attempted(idem):
                prior = self.store.history(self.run, ctx.lead.id)
                require(not any(e["event_type"] in {"message.queued", "message.received", "simulation.started"}
                                for e in prior), "Existing contact before written introduction")
            if action == "message" and ctx.state.get("stage") in {"answer_fact", "invite_after_answer"}:
                # After dispatch the new message itself may be the last outbound.
                # Replay the same payload only while the original question is current.
                attempted = self.store.attempted(idem)
                parent = (ctx.state.get("pending_fact") or {}).get("parent") if ctx.state["stage"] == "answer_fact" else ctx.state.get("intro_message")
                parent = None if attempted else parent
                history = self.store.history(self.run, ctx.lead.id)
                source = ctx.state.get("reply_to")
                expired = ctx.state["stage"] == "invite_after_answer" and not recent_customer_reply(history, source, ctx.now)
                if expired or not current_customer_answer(history, source, parent):
                    if attempted:
                        raise SandboxError(0, "MESSAGE_RECEIPT_UNKNOWN")
                    raise SupersededAnswer("Ticket question no longer current")
                fact = ctx.state.get("pending_fact") or {}
                if ctx.state["stage"] == "answer_fact" and fact.get("topic") == "event_info":
                    require(any(m.get("message_id") == source and m["text"] == fact["text"]
                                for e in history if (m := customer_inbound(e))), "Unverified event question")
            if action in {"approval", "hold", "confirm"}:
                history = self.store.history(self.run, ctx.lead.id)
                evidence = ctx.state.get("evidence")
                if (not current_customer_answer(history, evidence, closing_prompt(ctx.state))
                        or not any(m.get("message_id") == evidence and m.get("text") == ctx.state.get("answer")
                                   for e in history if (m := customer_inbound(e)))):
                    raise SupersededAnswer("Customer answer no longer current")
            requested_price = False
            follow_request = ctx.state.get("follow_price_request")
            after_follow = follow_request and follow_request == ctx.state.get("reply_to")
            invitation = (ctx.state.get("follow_fact") if after_follow else
                          ctx.state.get("quote_invitation") or ctx.state.get("intro_message"))
            price_request = follow_request if after_follow else ctx.state.get("invited_request")
            if (invitation and price_request and price_request == ctx.state.get("reply_to")
                    and (action == "quote" or action == "message" and ctx.state.get("act") == "offer")):
                source = ctx.state.get("reply_to")
                history = self.store.history(self.run, ctx.lead.id)
                attempted = self.store.attempted(idem)
                if (not recent_customer_reply(history, source, ctx.now)
                        or not current_customer_answer(history, source, None if attempted and action == "message" else invitation)):
                    if attempted and action == "message":
                        raise SandboxError(0, "MESSAGE_RECEIPT_UNKNOWN")
                    raise SupersededAnswer("Customer quote request no longer current")
                reply = next((m for e in reversed(history) if (m := customer_inbound(e)).get("message_id") == source), {})
                require(explicit_quote_request(reply.get("text", "")) or accepts_quote_invitation(reply.get("text", "")),
                        "No explicit request for this price")
                requested_price = (bool(ctx.state.get("quote_invitation")) and action == "message" and body.get("in_reply_to") == source
                                   and body.get("thread_id") == invitation["thread_id"] and body.get("channel") == invitation["channel"])
            authorize(action, body, ctx, replay_confirm=replay, requested_price_reply=requested_price)
            self.store.mark_sent(idem)

            if action == "patch":
                require(if_match, "CRM patch requires its source ETag")
                headers["If-Match"] = if_match

        headers = {"Idempotency-Key": idem}
        previously_sent = action == "confirm" and self.store.attempted(idem)
        try:
            result = await self._request(method, route, refresh=refresh, before=before, json=body, headers=headers)
        except SandboxError as exc:
            exc.uncertain |= previously_sent
            if exc.code in {"OPTED_OUT", "CHANNEL_CONSENT_REQUIRED"}:
                if action in {"approval", "hold", "confirm"}:
                    scope = ctx.state.get("closing_channel", "email")
                else:
                    scope = body.get("channel") or ("voice" if action in {"start", "turn"} else "all")
                self.store.suppress(self.run, ctx.lead.id, "all" if ctx.lead.permissions.opted_out_all else scope)
            raise
        self.store.finish(idem, result)
        return result

    async def evaluate(self, scenario, version, round_id):
        authorize_evaluation(self.expected_kind, scenario)
        body = {"agent_version": version}
        if scenario is not None:
            body["scenario_id"] = scenario
        key_id = key(self.run, scenario or "all", "evaluate", round_id)
        cached = self.store.prepare(key_id, "POST", "dev/evaluate", body)
        if cached is not None:
            return cached
        current = {}

        async def refresh():
            nonlocal current
            current = await self.read("runs/current")

        def before():
            self.verify_run(current)
            authorize_evaluation(current.get("kind"), scenario)
            self.store.mark_sent(key_id)

        result = await self._request("POST", "dev/evaluate", refresh=refresh, before=before,
                                     json=body, headers={"Idempotency-Key": key_id})
        self.store.finish(key_id, result)
        return result
