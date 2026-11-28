"""Durable, run-scoped checkpoints. A pending write reuses its original HTTP key."""
import json
import sqlite3
from pathlib import Path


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
        """)

    def state(self, run, lead):
        row = self.db.execute("SELECT data FROM leads_local WHERE run=? AND lead=?", (run, lead)).fetchone()
        return json.loads(row[0]) if row else {}

    def save(self, run, lead, state, action):
        with self.db:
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
                self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",
                                (run, e["event_id"], e.get("lead_id"), kind, data))
                if kind not in known:
                    self.db.execute("INSERT OR IGNORE INTO unknown_events VALUES(?,?,?)", (run, kind, data))
            if cursor is not None:
                self.db.execute("INSERT OR REPLACE INTO cursor VALUES(?,?)", (run, cursor))

    def history(self, run, lead):
        rows = self.db.execute("SELECT data FROM events WHERE run=? AND lead=? ORDER BY rowid", (run, lead))
        return sorted((json.loads(r[0]) for r in rows), key=lambda e: e.get("sequence", 0))

    def close(self):
        self.db.close()
