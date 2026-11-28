import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import random

import httpx

from agent.config import SANDBOX
from agent.core.compliance import authorize, path_id, require
from agent.core.idempotency import key
from agent.runtime.limiter import AdaptiveLimiter


class SandboxError(Exception):
    def __init__(self, status, code):
        self.status, self.code = status, code
        super().__init__(f"Sandbox HTTP {status}: {code}")


# A new writable endpoint must declare its purpose and pass core.compliance.
WRITES = {"start": ("POST", "simulations/start"), "turn": ("POST", "simulations/{session}/turns"),
          "end": ("POST", "simulations/{session}/end"), "quote": ("POST", "quotes"),
          "message": ("POST", "messages"), "approval": ("POST", "dev/customer-approval"),
          "hold": ("POST", "ticket-holds"), "confirm": ("POST", "orders/confirm"),
          "release": ("DELETE", "ticket-holds/{hold}"),
          "patch": ("PATCH", "leads/{lead}"), "activity": ("POST", "activities"),
          "evaluate": ("POST", "dev/evaluate")}
READS = {"me", "runs/current", "event", "tickets", "campaigns", "leads", "events", "orders",
         "policies", "agenda", "faq", "meeting-slots", "scenarios"}


def delay(response, attempt):
    raw = response.headers.get("Retry-After") if response is not None else None
    if raw:
        try:
            return max(0, float(raw))
        except ValueError:
            return max(0, (parsedate_to_datetime(raw) - datetime.now(timezone.utc)).total_seconds())
    return min(8, 0.2 * 2**attempt) + random.uniform(0, 0.1)


class Sandbox:
    def __init__(self, api_key, store, *, transport=None, sleep=asyncio.sleep):
        self._http = httpx.AsyncClient(base_url=SANDBOX + "/", transport=transport, timeout=10,
                                       trust_env=False, follow_redirects=False,
                                       headers={"Authorization": "Bearer " + api_key})
        self.store = store
        self.limiter = AdaptiveLimiter()
        self.sleep = sleep
        self.run = None
        self.etags = {}
        self.last_request_id = None

    async def close(self):
        await self._http.aclose()

    async def _request(self, method, path, *, before=None, **kwargs):
        require(method == "GET" or before is not None, "Every write requires compliance")
        for attempt in range(5):
            response = None
            if before:
                await before()
            async with self.limiter.slot():
                try:
                    response = await self._http.request(method, path, **kwargs)
                except httpx.TransportError:
                    error = SandboxError(0, "TRANSPORT_ERROR")
                else:
                    self.last_request_id = response.headers.get("X-Request-Id")
                    if response.is_success:
                        self.limiter.observe(response.headers.get("X-RateLimit-Remaining") == "0")
                        if method == "GET" and "ETag" in response.headers:
                            self.etags[path] = response.headers["ETag"]
                        return response.json() if response.content else {}
                    try:
                        code = response.json()["error"]["code"]
                    except (KeyError, ValueError, TypeError):
                        code = "UNEXPECTED_RESPONSE"
                    error = SandboxError(response.status_code, code)
                    if response.status_code not in {429, 500, 502, 503, 504} and code != "IDEMPOTENCY_IN_PROGRESS":
                        raise error
            self.limiter.observe(True)
            if attempt == 4:
                raise error
            await self.sleep(delay(response, attempt))

    async def read(self, path, **params):
        parts = path.split("/")
        if path not in READS:
            require(len(parts) == 2 and parts[0] in {"leads", "quotes", "orders", "messages", "ticket-holds"}
                    or len(parts) == 3 and parts[0] == "runs" and parts[2] in {"state", "audit"}, "Unknown GET")
            path_id(parts[1])
        return await self._request("GET", path, params={k: v for k, v in params.items() if v is not None})

    async def write(self, action, body, ctx, intent, *, refresh):
        method, pattern = WRITES[action]
        route = pattern.format(session=path_id(ctx.state.get("session_id") or "unused"), lead=path_id(ctx.lead.id),
                               hold=path_id(ctx.state.get("hold_id") or "unused"))
        idem = key(self.run, ctx.lead.id, action, intent)
        cached = self.store.prepare(idem, method, route, body)
        if cached is not None:
            return cached

        async def before():
            await refresh()
            replay = action == "confirm" and self.store.attempted(idem)
            authorize(action, body, ctx, replay_confirm=replay)
            self.store.mark_sent(idem)

        headers = {"Idempotency-Key": idem}
        if action == "patch" and route in self.etags:
            headers["If-Match"] = self.etags[route]
        result = await self._request(method, route, before=before, json=body, headers=headers)
        self.store.finish(idem, result)
        return result
