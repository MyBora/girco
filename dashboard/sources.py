"""Read-only access to the agent's SQLite state and to the sandbox the agent talks to.

Nothing here writes. The agent database is opened with SQLite mode=ro. The mock sandbox is
read from the `mock_world` table through MockSandbox.get (the same code that answers the
agent's GET requests). The official sandbox is read with GET requests only, cached briefly
so the dashboard never competes with the agent for rate limit.
"""

import json
import sqlite3
import time
from pathlib import Path

import httpx

from agent.adapters.mock_sandbox import MockSandbox
from agent.config import ROOT, SANDBOX, Settings
from agent.core.privacy import redact_fields


def ro_connect(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(str(path))
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
    db.row_factory = sqlite3.Row
    return db


def _rows(db, sql, args=()):
    try:
        return db.execute(sql, args).fetchall()
    except sqlite3.OperationalError as exc:  # table not created yet in a fresh database
        if "no such table" in str(exc):
            return []
        raise


def read_agent_db(path: Path, run: str | None = None) -> dict:
    """One consistent read transaction over the agent's state for a single run."""
    db = ro_connect(path)
    try:
        db.execute("BEGIN")
        runs = [dict(r) for r in _rows(db, "SELECT run, environment, clock FROM crm_runs ORDER BY rowid DESC")]
        if run is None:
            run = runs[0]["run"] if runs else None
        if run is None:
            raise LookupError("No run recorded in this database yet")
        world = _rows(db, "SELECT data FROM mock_world WHERE id=1")
        return {
            "run": run,
            "runs": runs,
            "run_row": next((r for r in runs if r["run"] == run), None),
            "states": {r["lead"]: json.loads(r["data"]) for r in _rows(db, "SELECT lead, data FROM leads_local WHERE run=?", (run,))},
            "events": [
                {"rowid": r["rowid"], **json.loads(r["data"])}
                for r in _rows(db, "SELECT rowid, data FROM events WHERE run=? ORDER BY rowid", (run,))
            ],
            "outbox": [
                {
                    "rowid": r["rowid"],
                    "key": r["key"],
                    "request": json.loads(r["request"]),
                    "response": json.loads(r["response"]) if r["response"] is not None else None,
                }
                for r in _rows(db, "SELECT rowid, key, request, response FROM outbox ORDER BY rowid")
            ],
            "dispatched": {r["key"] for r in _rows(db, "SELECT key FROM dispatched")},
            "decisions": [
                dict(r) for r in _rows(db, "SELECT rowid, lead, action, evidence FROM decisions WHERE run=? ORDER BY rowid", (run,))
            ],
            "crm_records": [
                {"lead": r["lead"], "source": r["source"], "synced": bool(r["synced"]), **json.loads(r["data"])}
                for r in _rows(db, "SELECT lead, source, data, synced FROM crm_records WHERE run=? ORDER BY rowid", (run,))
            ],
            "profiles": {
                r["lead"]: {"initial_stage": r["initial_stage"], **json.loads(r["data"])}
                for r in _rows(db, "SELECT lead, initial_stage, data FROM crm_profiles WHERE run=?", (run,))
            },
            "dnc": [dict(r) for r in _rows(db, "SELECT lead, channel FROM dnc WHERE run=?", (run,))],
            "cursor": next((r["value"] for r in _rows(db, "SELECT value FROM cursor WHERE run=?", (run,))), None),
            "unknown_events": [r["kind"] for r in _rows(db, "SELECT kind FROM unknown_events WHERE run=?", (run,))],
            "mock_world": json.loads(world[0]["data"]) if world else None,
        }
    finally:
        db.rollback()
        db.close()


class MockView:
    """Answers GETs exactly like the mock sandbox, from its persisted world, without writing."""

    environment = "mock"
    ticking_clock = False  # the mock clock only moves when a test moves it

    def __init__(self, world: dict):
        mock = MockSandbox.__new__(MockSandbox)  # skip __init__: it creates tables and persists
        mock.seed = json.loads((ROOT / "data/seed/seed.json").read_text(encoding="utf8"))
        mock.data = world
        mock.db = None
        self.mock = mock
        self.errors = []

    def get(self, path, **params):
        return self.mock.get(path, params)

    def pages(self, path, **params):
        rows, cursor = [], None
        while True:
            page = self.get(path, **({**params, "cursor": cursor} if cursor else params), limit=200)
            if isinstance(page, list):
                return page
            rows.extend(page["data"])
            if not page.get("has_more"):
                return rows
            cursor = page["next_cursor"]


class LiveView:
    """GET-only client for the official sandbox, with a short cache per request."""

    ticking_clock = True

    def __init__(self, environment: str, ttl: float = 10.0):
        key = Settings.load().sandbox_key.get_secret_value()
        if not key:
            raise RuntimeError("SANDBOX_API_KEY is not set in .env; cannot read the official sandbox")
        self.environment = environment
        self.ttl = ttl
        self.http = httpx.Client(
            base_url=SANDBOX + "/", timeout=5, trust_env=False, follow_redirects=False,
            headers={"Authorization": "Bearer " + key},
        )
        self.cache: dict[str, tuple[float, object]] = {}
        self.errors: list[str] = []

    def get(self, path, **params):
        params = {k: v for k, v in params.items() if v is not None}
        ident = path + "?" + json.dumps(params, sort_keys=True)
        hit = self.cache.get(ident)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        try:
            response = self.http.get(path, params=params)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            # Never log bodies or headers: they can contain identifiers or credentials.
            self.errors.append(f"GET {path}: {type(exc).__name__}")
            raise
        self.cache[ident] = (time.monotonic(), data)
        return data

    def events(self, run):
        # The event feed uses an opaque "after" cursor, unlike CRM pagination.
        if getattr(self, "_event_run", None) != run:
            self._event_run, self._after, self._events = run, None, {}
        cursor = self._after
        visited = {cursor}
        while True:
            page = self.get("events", after=cursor, limit=200)
            for event in page["data"]:
                if event.get("run_id") != run:
                    raise ValueError("Event belongs to another run")
                self._events[event["event_id"]] = redact_fields(event)
            cursor = page.get("next_cursor") or cursor
            if not page["has_more"]:
                break
            if cursor in visited:
                raise ValueError("Non-advancing event cursor")
            visited.add(cursor)
        self._after = cursor
        records = sorted(self._events.values(), key=lambda e: e["sequence"])[-2000:]
        self._events = {event["event_id"]: event for event in records}
        return records

    def pages(self, path, **params):
        rows, cursor, seen = [], None, set()
        while True:
            page = self.get(path, cursor=cursor, limit=200, **params)
            if isinstance(page, list):
                return page
            rows.extend(page["data"])
            nxt = page.get("next_cursor")
            if not page.get("has_more", bool(nxt)):
                return rows
            if not nxt or nxt in seen:
                raise ValueError(f"Incomplete pagination for {path}")
            seen.add(nxt)
            cursor = nxt
