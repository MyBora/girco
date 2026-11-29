"""Start the agent and dashboard on the same database from the project root."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from agent.config import ROOT, Settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--official", action="store_true", help="Connect to the official dev run in read-only mode")
    parser.add_argument("--port", type=int, help="Local dashboard port (mock 8127, official 8128)")
    args = parser.parse_args()
    port = args.port if args.port is not None else (8128 if args.official else 8127)
    if not 1 <= port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.official and not Settings.load().sandbox_key.get_secret_value():
        parser.exit(1, "Official dev setup needs ATLAS_SANDBOX_API_KEY in the project .env.\n")
    db = ROOT / ".runtime" / ("dev.sqlite" if args.official else "mock.sqlite")
    base = f"http://127.0.0.1:{port}"
    try:
        with build_opener(ProxyHandler({})).open(base + "/api/health", timeout=2) as r:
            health = json.load(r)
        if not isinstance(health, dict) or not health.get("ok") or health.get("db") != str(db) or health.get("replay"):
            parser.error("This port already serves another data source. Use a different --port.")
        running = True
    except (ValueError, TimeoutError):
        parser.error("This port is in use. Use a different --port.")
    except URLError as exc:
        if not isinstance(exc.reason, ConnectionRefusedError):
            parser.error("This port is unavailable. Use a different --port.")
        running = False

    mode = ["--check", "--live-dev"] if args.official else ["--m1", "--lead", "lead_014"]
    result = subprocess.run([sys.executable, "-m", "agent.runtime.main", *mode, "--db", str(db)], cwd=ROOT)
    if result.returncode:
        raise SystemExit(result.returncode)
    page = base + ("/#/" if args.official else "/?lead=lead_014#/")
    print(f"Atlas dashboard: {page}", flush=True)
    if not running:
        os.chdir(ROOT)
        os.execv(sys.executable, [sys.executable, "-m", "dashboard.server", "--db", str(db), "--port", str(port)])


if __name__ == "__main__":
    main()
