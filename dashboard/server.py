"""Local demo dashboard server. Standard library only; reads the agent's state without writing it.

    .venv/bin/python -m dashboard.server                       # .runtime/mock.sqlite
    .venv/bin/python -m dashboard.server --db .runtime/dev.sqlite
    .venv/bin/python -m dashboard.server --replay dashboard/cache/<file>.json

Routes
    GET  /api/snapshot?lead=<id>   full dashboard state (LIVE, or REPLAY from the last good snapshot)
    GET  /api/health
    POST /api/drills/<fault>       runs dashboard.fault_drill in a separate mock database (mock only)
    GET  /*                        the built web app in dashboard/static
"""

import argparse
import json
import mimetypes
import re
import subprocess
import sys
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from agent.config import ROOT
from dashboard.snapshot import SCHEMA, Builder, now_iso
from dashboard.sources import LiveView, MockView, read_agent_db

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
FAULTS = ("lost_confirm", "duplicate_events", "sold_out", "failed_delivery")


class Dashboard:
    def __init__(self, db: Path, run: str | None, cache_dir: Path, drills_dir: Path, live_ttl: float):
        self.db = db.resolve()
        self.run = run
        self.cache_dir = cache_dir
        self.drills_dir = drills_dir
        self.live_ttl = live_ttl
        self.live: LiveView | None = None
        self.lock = threading.Lock()
        self.drill_lock = threading.Lock()

    def view_for(self, raw):
        world = raw["mock_world"]
        env = (raw["run_row"] or {}).get("environment")
        if world and world.get("run_id") == raw["run"]:
            return MockView(world)
        if env in {"dev", "hidden"}:
            if self.live is None or self.live.environment != env:
                self.live = LiveView(env, self.live_ttl)
            return self.live
        raise LookupError(f"Run {raw['run']} has no readable sandbox (environment {env!r})")

    def cache_file(self, lead):
        tag = re.sub(r"[^A-Za-z0-9_-]", "_", f"{self.db.stem}-{lead or 'default'}")
        return self.cache_dir / f"snapshot-{tag}.json"

    def snapshot(self, lead):
        with self.lock:
            raw = read_agent_db(self.db, self.run)
            data = Builder(raw, self.view_for(raw), self.db, self.drills_dir).build(lead)
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            body = json.dumps(data, ensure_ascii=False)
            for name in {lead, data.get("focus_lead_id"), None}:
                path = self.cache_file(name)
                tmp = path.with_suffix(".tmp")
                tmp.write_text(body, encoding="utf8")
                tmp.replace(path)
        except OSError:
            pass  # the cache only serves REPLAY; live data is unaffected
        return data

    def cached(self, lead):
        for name in (lead, None):
            path = self.cache_file(name)
            if path.exists():
                data = json.loads(path.read_text(encoding="utf8"))
                if data.get("meta", {}).get("schema") == SCHEMA:  # never replay another version's snapshot
                    return data
        return None


def replay(snapshot, reason):
    snapshot = dict(snapshot)
    snapshot["meta"] = {**snapshot["meta"], "mode": "replay", "replay_reason": reason, "served_at": now_iso()}
    return snapshot


def make_handler(app: Dashboard, replay_file: Path | None):
    class Handler(BaseHTTPRequestHandler):
        server_version = "girco-dashboard"

        def log_message(self, *args):  # keep the terminal quiet during a live demo
            pass

        def send(self, status, body: bytes, ctype="application/json; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def json(self, status, value):
            self.send(status, json.dumps(value, ensure_ascii=False, default=str).encode())

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/api/snapshot":
                lead = (parse_qs(url.query).get("lead") or [None])[0]
                if lead and not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", lead):
                    return self.json(400, {"error": "invalid lead id"})
                if replay_file:
                    return self.json(200, replay(json.loads(replay_file.read_text(encoding="utf8")),
                                                 f"Forced replay from {replay_file.name}"))
                try:
                    return self.json(200, app.snapshot(lead))
                except Exception as exc:
                    cached = app.cached(lead)
                    if cached is None:
                        return self.json(503, {"mode": "unavailable", "error": f"{type(exc).__name__}: {exc}"})
                    return self.json(200, replay(cached, f"Live read failed ({type(exc).__name__}); serving last good snapshot"))
            if url.path == "/api/health":
                return self.json(200, {"ok": True, "db": str(app.db), "replay": str(replay_file) if replay_file else None})
            return self.static(url.path)

        def do_POST(self):
            match = re.fullmatch(r"/api/drills/([a-z_]+)", urlparse(self.path).path)
            if not match or match[1] not in FAULTS:
                return self.json(404, {"error": "unknown drill"})
            if not app.drill_lock.acquire(blocking=False):
                return self.json(409, {"error": "a drill is already running"})
            try:
                done = subprocess.run(
                    [sys.executable, "-m", "dashboard.fault_drill", "--fault", match[1], "--out", str(app.drills_dir)],
                    cwd=ROOT, capture_output=True, text=True, timeout=120,
                )
                if done.returncode:
                    return self.json(500, {"error": "drill failed", "detail": done.stderr[-400:]})
                return self.json(200, json.loads(done.stdout))
            finally:
                app.drill_lock.release()

        def static(self, path):
            target = (STATIC / path.lstrip("/")).resolve()
            if not target.is_relative_to(STATIC) or not target.is_file():
                target = STATIC / "index.html"
            if not target.exists():
                return self.send(404, b"Build the web app first: cd dashboard/web && npm ci && npm run build",
                                 "text/plain; charset=utf-8")
            ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
            if ctype.startswith("text/") or ctype in {"application/javascript"}:
                ctype += "; charset=utf-8"
            return self.send(HTTPStatus.OK, target.read_bytes(), ctype)

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", type=Path, default=ROOT / ".runtime" / "mock.sqlite")
    parser.add_argument("--run", help="Run id, if the database holds more than one")
    parser.add_argument("--port", type=int, default=8100)
    parser.add_argument("--replay", type=Path, help="Serve this snapshot JSON only (forced REPLAY)")
    parser.add_argument("--live-ttl", type=float, default=10.0, help="Seconds to cache official sandbox GETs")
    args = parser.parse_args()
    mimetypes.add_type("application/javascript", ".js")
    mimetypes.add_type("font/woff2", ".woff2")
    app = Dashboard(args.db, args.run, HERE / "cache", ROOT / ".runtime" / "drills", args.live_ttl)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(app, args.replay.resolve() if args.replay else None))
    print(f"Dashboard on http://127.0.0.1:{args.port}  ·  state {app.db}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
