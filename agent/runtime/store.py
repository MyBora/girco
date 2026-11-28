"""Durable, run-scoped checkpoints. A pending write reuses its original HTTP key."""
import json
import sqlite3
from pathlib import Path
from agent.runtime.event_loop import suppressions


class Store:
    def __init__(self, path: str | Path):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS leads_local(run TEXT, lead TEXT, data TEXT NOT NULL,
                PRIMARY KEY(run, lead));
            CREATE TABLE IF NOT EXISTS events(run TEXT, id TEXT, lead TEXT, kind TEXT, data TEXT,
                PRIMARY KEY(run,id));
            CREATE INDEX IF NOT EXISTS events_by_lead ON events(run,lead,kind);
            CREATE TABLE IF NOT EXISTS cursor(run TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS unknown_events(run TEXT, kind TEXT, sample TEXT, PRIMARY KEY(run,kind));
            CREATE TABLE IF NOT EXISTS outbox(key TEXT PRIMARY KEY, request TEXT NOT NULL, response TEXT);
            CREATE TABLE IF NOT EXISTS dispatched(key TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS decisions(run TEXT, lead TEXT, action TEXT, evidence TEXT);
            CREATE TABLE IF NOT EXISTS llm_cache(key TEXT PRIMARY KEY, data TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS worker_queue(run TEXT, lead TEXT, due REAL NOT NULL,
                seen INTEGER NOT NULL, PRIMARY KEY(run,lead));
            CREATE TABLE IF NOT EXISTS dnc(run TEXT, lead TEXT, channel TEXT, PRIMARY KEY(run,lead,channel));
            CREATE TABLE IF NOT EXISTS booked_leads(run TEXT, lead TEXT, PRIMARY KEY(run,lead));
        """)
        # M1 databases already have saved inbound events and per-actor opt-outs.
        if self.db.execute("PRAGMA user_version").fetchone()[0] == 0:
            with self.db:
                for run, lid, raw in self.db.execute("SELECT run,lead,data FROM events WHERE kind='message.received'"):
                    self._suppress(run, lid, suppressions([json.loads(raw)]))
                for run, lid, raw in self.db.execute("SELECT run,lead,data FROM leads_local"):
                    self._suppress(run, lid, json.loads(raw).get("dnc", []))
                self.db.execute("PRAGMA user_version=1")

    def state(self, run, lead):
        row = self.db.execute("SELECT data FROM leads_local WHERE run=? AND lead=?", (run, lead)).fetchone()
        return json.loads(row[0]) if row else {}

    def save(self, run, lead, state, action):
        with self.db:
            self._suppress(run, lead, state.get("dnc", []))
            self.db.execute("INSERT OR REPLACE INTO leads_local VALUES(?,?,?)",
                            (run, lead, json.dumps(state)))
            self.db.execute("INSERT INTO decisions VALUES(?,?,?,?)",
                            (run, lead, action, state.get("evidence", "")))

    def prepare(self, key, method, path, payload):
        request = json.dumps([method, path, payload], sort_keys=True)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO outbox VALUES(?,?,NULL)", (key, request))
            saved, result = self.db.execute("SELECT request,response FROM outbox WHERE key=?", (key,)).fetchone()
            if saved != request:
                raise ValueError("Conflicting durable intent")
        return json.loads(result) if result is not None else None

    def finish(self, key, result):
        with self.db:
            self.db.execute("UPDATE outbox SET response=? WHERE key=?", (json.dumps(result), key))

    def attempted(self, key):
        return self.db.execute("SELECT 1 FROM dispatched WHERE key=?", (key,)).fetchone() is not None

    def mark_sent(self, key):
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO dispatched VALUES(?)", (key,))

    def cursor(self, run):
        row = self.db.execute("SELECT value FROM cursor WHERE run=?", (run,)).fetchone()
        return row[0] if row else None

    def ingest(self, run, events, cursor, known):
        with self.db:
            for e in events:
                if e.get("run_id", run) != run:
                    raise ValueError("Event belongs to another run")
                kind = e["event_type"]
                data = json.dumps(e)
                inserted = self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",
                                           (run, e["event_id"], e.get("lead_id"), kind, data))
                if inserted.rowcount and e.get("lead_id"):
                    self._suppress(run, e["lead_id"], suppressions([e]))
                if kind not in known:
                    self.db.execute("INSERT OR IGNORE INTO unknown_events VALUES(?,?,?)", (run, kind, data))
            if cursor is not None:
                self.db.execute("INSERT OR REPLACE INTO cursor VALUES(?,?)", (run, cursor))

    def history(self, run, lead):
        rows = self.db.execute("SELECT data FROM events WHERE run=? AND lead=? ORDER BY rowid", (run, lead))
        return sorted((json.loads(r[0]) for r in rows), key=lambda e: e.get("sequence", 0))

    def _suppress(self, run, lead, channels):
        self.db.executemany("INSERT OR IGNORE INTO dnc VALUES(?,?,?)",
                            ((run, lead, ch) for ch in channels))

    def suppress(self, run, lead, *channels):
        with self.db:
            self._suppress(run, lead, channels)

    def suppressed(self, run, lead):
        return {r[0] for r in self.db.execute("SELECT channel FROM dnc WHERE run=? AND lead=?", (run, lead))}

    def booking_observed(self, run, lead):
        return self.db.execute("""SELECT 1 FROM booked_leads WHERE run=? AND lead=?
                                  UNION ALL SELECT 1 FROM events WHERE run=? AND lead=?
                                  AND kind='order.confirmed_mock' LIMIT 1""", (run, lead, run, lead)).fetchone() is not None

    def remember_bookings(self, run, orders):
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO booked_leads VALUES(?,?)",
                                ((run, row["lead_id"]) for row in orders if row.get("state") != "cancelled"))

    def crm_changes(self, run, after):
        return self.db.execute("SELECT lead,MAX(rowid) FROM events WHERE run=? AND kind='lead.updated' "
                               "AND rowid>? GROUP BY lead", (run, after)).fetchall()

    def close(self):
        self.db.close()

    def wake_signals(self, run):
        rows = self.db.execute("""
            SELECT lead, MAX(rowid) FROM events WHERE run=? AND kind IN
            ('message.received','lead.updated','order.confirmed_mock','eligibility.approved',
             'eligibility.rejected','matchmaking.approved','matchmaking.rejected')
            GROUP BY lead""", (run,))
        return dict(rows)

    def schedule(self, run):
        return {lid: (due, seen) for lid, due, seen in self.db.execute(
            "SELECT lead,due,seen FROM worker_queue WHERE run=?", (run,))}

    def defer(self, run, lid, due, seen):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO worker_queue VALUES(?,?,?,?)", (run, lid, due, seen))
