"""Durable, run-scoped checkpoints. A pending write reuses its original HTTP key."""
import json
import sqlite3
from pathlib import Path
from agent.core.acceptance import asks_ticket_price, opt_out
from agent.core.models import OrderReceipt
from agent.core.privacy import redact_fields
from agent.runtime.event_loop import customer_inbound, message_event, suppressions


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
            CREATE TABLE IF NOT EXISTS booking_discrepancies(run TEXT, lead TEXT, PRIMARY KEY(run,lead));
            CREATE TABLE IF NOT EXISTS existing_orders(run TEXT, lead TEXT, order_id TEXT, state TEXT,
                PRIMARY KEY(run,lead,order_id,state));
            CREATE TABLE IF NOT EXISTS crm_runs(run TEXT PRIMARY KEY, environment TEXT, clock TEXT);
            CREATE TABLE IF NOT EXISTS crm_profiles(run TEXT, lead TEXT, initial_stage TEXT, data TEXT,
                PRIMARY KEY(run,lead));
            CREATE TABLE IF NOT EXISTS crm_records(run TEXT, lead TEXT, source TEXT, data TEXT,
                synced INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(run,lead,source));
            CREATE INDEX IF NOT EXISTS crm_pending ON crm_records(run,lead,synced);
            CREATE TABLE IF NOT EXISTS travel_trials(run TEXT, lead TEXT, tier TEXT, language TEXT, turn_no INTEGER,
                phase TEXT NOT NULL, arm TEXT NOT NULL, trigger_id TEXT, question TEXT, sent_text TEXT,
                reply_id TEXT, reply TEXT, outcome TEXT, PRIMARY KEY(run,lead));
            CREATE INDEX IF NOT EXISTS travel_cohort ON travel_trials(run,tier,language,turn_no);
        """)
        # Reapply expanded opt-out recognition to saved evidence. Existing blocks are additive.
        if self.db.execute("PRAGMA user_version").fetchone()[0] < 8:
            with self.db:
                for run, lid, raw in self.db.execute("""SELECT run,lead,data FROM events WHERE lead IS NOT NULL
                        AND kind IN ('message.received','consent.revoked')"""):
                    self._suppress(run, lid, suppressions([message_event(json.loads(raw))]))
                for run, lid, raw in self.db.execute("SELECT run,lead,data FROM leads_local"):
                    state = json.loads(raw)
                    self._suppress(run, lid, state.get("dnc", []))
                    turn = state.get("next_turn") or {}
                    if isinstance(turn, dict) and turn.get("speaker") == "customer" and isinstance(turn.get("text"), str):
                        scope = opt_out(turn.get("text", ""), "voice")
                        if scope:
                            self._suppress(run, lid, [scope])
                    if state.get("terminal") == "email follow-up not requested":
                        last = next((m for e in reversed(self.history(run, lid)) if (m := customer_inbound(e))), {})
                        if asks_ticket_price(last.get("text", "")):
                            self.db.execute("UPDATE worker_queue SET due=0,seen=-1 WHERE run=? AND lead=?", (run, lid))
                    if (state.get("terminal") == "ineligible for this journey" and not state.get("turns")
                            and not state.get("touches") and not state.get("session_id") and not state.get("handoff")
                            and not self.suppressed(run, lid) and not self.booking_observed(run, lid)):
                        profile = self.db.execute("SELECT data FROM crm_profiles WHERE run=? AND lead=?"
                                                  " AND initial_stage NOT IN ('booked','not_interested')", (run, lid)).fetchone()
                        if profile:
                            lead = json.loads(profile[0])
                            p = lead["permissions"]
                            written = p["whatsapp"] or p["email"]
                            skipped_channel = (not p["voice"] and written) or (p["voice"] and not written)
                            if (lead["deal_stage"] not in {"booked", "not_interested"} and not p["opted_out_all"]
                                    and skipped_channel and not self.history(run, lid)):
                                state.update(stage="start", terminal=None)
                                self.db.execute("UPDATE leads_local SET data=? WHERE run=? AND lead=?", (json.dumps(state), run, lid))
                                self.db.execute("DELETE FROM worker_queue WHERE run=? AND lead=?", (run, lid))
                self.db.execute("PRAGMA user_version=8")

    def state(self, run, lead):
        row = self.db.execute("SELECT data FROM leads_local WHERE run=? AND lead=?", (run, lead)).fetchone()
        return json.loads(row[0]) if row else {}

    def save(self, run, lead, state, action, record=None):
        with self.db:
            previous = self.state(run, lead)
            if previous == state and not record:
                return
            self._suppress(run, lead, state.get("dnc", []))
            self.db.execute("INSERT OR REPLACE INTO leads_local VALUES(?,?,?)",
                            (run, lead, json.dumps(state)))
            if action in {"done", "stopped"}:
                self.db.execute("UPDATE travel_trials SET outcome='missing' WHERE run=? AND lead=? AND outcome IS NULL",
                                (run, lead))
            if previous.get("stage") != action:
                self.db.execute("INSERT INTO decisions VALUES(?,?,?,?)",
                                (run, lead, action, state.get("evidence", "")))
            if record:
                self.db.execute("INSERT OR IGNORE INTO crm_records(run,lead,source,data) VALUES(?,?,?,?)",
                                (run, lead, record["source"], json.dumps(record)))

    def profiles(self, run, leads):
        with self.db:
            self.db.executemany("""INSERT INTO crm_profiles VALUES(?,?,?,?)
                ON CONFLICT(run,lead) DO UPDATE SET data=excluded.data WHERE data IS NOT excluded.data""",
                ((run, lead.id, lead.deal_stage, lead.model_dump_json(include={
                    "name", "permissions", "deal_stage", "next_action", "key_objection"
                })) for lead in leads))

    def clock(self, run, environment, now):
        with self.db:
            self.db.execute("""INSERT INTO crm_runs VALUES(?,?,?) ON CONFLICT(run) DO UPDATE
                SET clock=excluded.clock WHERE clock < excluded.clock""", (run, environment, now))

    def pending_crm(self, run, lead):
        rows = self.db.execute("SELECT data FROM crm_records WHERE run=? AND lead=? AND synced=0 ORDER BY rowid",
                               (run, lead))
        return [json.loads(row[0]) for row in rows]

    def synced(self, run, lead, source):
        with self.db:
            self.db.execute("UPDATE crm_records SET synced=1 WHERE run=? AND lead=? AND source=?",
                            (run, lead, source))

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
                data = json.dumps(redact_fields(e))
                inserted = self.db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?,?,?)",
                                           (run, e["event_id"], e.get("lead_id"), kind, data))
                if inserted.rowcount and e.get("lead_id"):
                    self._suppress(run, e["lead_id"], suppressions([message_event(e)]))
                if kind not in known:
                    self.db.execute("INSERT OR IGNORE INTO unknown_events VALUES(?,?,?)", (run, kind, data))
            if cursor is not None:
                self.db.execute("INSERT OR REPLACE INTO cursor VALUES(?,?)", (run, cursor))

    def history(self, run, lead):
        rows = self.db.execute("SELECT data FROM events WHERE run=? AND lead=? ORDER BY rowid", (run, lead))
        return sorted((message_event(json.loads(r[0])) for r in rows),
                      key=lambda e: e["sequence"] if type(e.get("sequence")) is int else 0)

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

    def remember_bookings(self, run, orders, leads=()):
        current = {row["lead_id"] for row in orders if row.get("state") != "cancelled"}
        receipts = []
        for row in orders:
            try:
                receipt = OrderReceipt.model_validate(row)
            except ValueError:
                continue
            receipts.append((run, receipt.lead_id, receipt.order_id, receipt.state))
        with self.db:
            self.db.executemany("INSERT OR IGNORE INTO booked_leads VALUES(?,?)",
                                ((run, lid) for lid in current))
            self.db.execute("DELETE FROM existing_orders WHERE run=?", (run,))
            self.db.executemany("INSERT OR IGNORE INTO existing_orders VALUES(?,?,?,?)", receipts)
            for lead in leads:
                if lead.deal_stage == "booked" and lead.id not in current:
                    self.db.execute("INSERT OR IGNORE INTO booking_discrepancies VALUES(?,?)", (run, lead.id))
                else:
                    self.db.execute("DELETE FROM booking_discrepancies WHERE run=? AND lead=?", (run, lead.id))

    def crm_changes(self, run, after):
        return self.db.execute("SELECT lead,MAX(rowid) FROM events WHERE run=? AND kind='lead.updated' "
                               "AND rowid>? GROUP BY lead", (run, after)).fetchall()

    def close(self):
        self.db.close()

    def wake_signals(self, run):
        rows = self.db.execute("""
            SELECT lead, MAX(rowid) FROM events WHERE run=? AND kind IN
            ('message.received','message.delivered','message.failed','lead.updated','order.confirmed_mock','eligibility.approved',
             'eligibility.rejected','matchmaking.approved','matchmaking.rejected','consent.revoked','customer.approval_recorded')
            GROUP BY lead""", (run,))
        return dict(rows)

    def schedule(self, run):
        return {lid: (due, seen) for lid, due, seen in self.db.execute(
            "SELECT lead,due,seen FROM worker_queue WHERE run=?", (run,))}

    def defer(self, run, lid, due, seen):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO worker_queue VALUES(?,?,?,?)", (run, lid, due, seen))
