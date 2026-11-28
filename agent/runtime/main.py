"""Run from the repository root. Mock is the default transport."""
import argparse
import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path

from filelock import FileLock, Timeout

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox, SandboxError
from agent.config import ROOT, Settings
from agent.core.compliance import Blocked
from agent.runtime.actor import Journey, bootstrap
from agent.runtime.store import Store


async def execute(args, db):
    cfg = Settings.load()
    if args.live_dev and not cfg.sandbox_key.get_secret_value():
        raise ValueError("Set SANDBOX_API_KEY locally for an authorized dev run.")
    world = None if args.live_dev else MockSandbox(db.db)
    if args.with_llm and not cfg.llm_key.get_secret_value():
        raise ValueError("Set LLM_API_KEY locally for --with-llm.")
    use_model = bool((args.with_llm or args.live_dev) and cfg.llm_key.get_secret_value())
    if use_model and cfg.provider != "openai":
        raise ValueError("M1 implements the OpenAI structured-output adapter; set LLM_PROVIDER=openai.")
    model = Perception(db, cfg.model, cfg.llm_key.get_secret_value() if use_model else "")
    api = Sandbox(cfg.sandbox_key.get_secret_value() if args.live_dev else "mock",
                  db, transport=world.transport if world else None)
    try:
        run, leads, tickets, campaigns = await bootstrap(api)
        result = {"environment": "dev" if args.live_dev else "mock", "run_id": api.run, "kind": run["kind"],
                  "clock": run["clock"]["now"], "leads": len(leads), "tiers": len(tickets),
                  "perception": cfg.model if use_model else "local"}
        if args.check:
            return result
        j = Journey(api, model, run, leads[args.lead], tickets, campaigns, cfg.dev_helper or world is not None)
        s = await j.run()
        result.update(stage=s["stage"], reason=s.get("terminal"), voice_turns=s["turns"],
                      messages=s["touches"], quote_id=(s.get("quote") or {}).get("quote_id"), order_id=s.get("order_id"))
        if args.evaluate:
            if not args.live_dev:
                raise ValueError("The organizer evaluator requires --live-dev.")
            reports = {}
            for scenario in ("sc_02", "sc_13"):
                reports[scenario] = await j.write("evaluate", {"scenario_id": scenario, "agent_version": cfg.version},
                                                   f"{scenario}-{cfg.version}-{datetime.now(timezone.utc).isoformat()}")
            folder = ROOT / "eval" / "rounds" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
            folder.mkdir(parents=True)
            (folder / "scores.json").write_text(json.dumps(reports, indent=2), encoding="utf8")
            result["scores"] = str(folder / "scores.json")
        return result
    finally:
        await api.close()
        await model.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--m1", action="store_true")
    parser.add_argument("--lead", default="lead_014")
    parser.add_argument("--live-dev", action="store_true", help="Use only during the authorized sandbox window.")
    parser.add_argument("--with-llm", action="store_true", help="Use the configured paid model even with the offline sandbox.")
    parser.add_argument("--db", type=Path)
    parser.add_argument("--evaluate", action="store_true", help="Record official sc_02/sc_13 scores in an authorized dev run.")
    args = parser.parse_args()
    if args.evaluate and (not args.m1 or not args.live_dev):
        parser.error("--evaluate requires --m1 --live-dev")
    filename = "dev.sqlite" if args.live_dev else ("mock-llm.sqlite" if args.with_llm else "mock.sqlite")
    path = args.db or ROOT / ".runtime" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with FileLock(str(path) + ".lock", timeout=0):
            db = Store(path)
            try:
                result = asyncio.run(execute(args, db))
            finally:
                db.close()
        print(json.dumps(result, ensure_ascii=True, indent=2))
    except Timeout:
        parser.exit(1, "Another agent is using this state database.\n")
    except (ValueError, KeyError, SandboxError) as exc:
        # Only controlled operational errors may be printed. A schema error may contain input data.
        if isinstance(exc, (Blocked, SandboxError)) or type(exc) is ValueError:
            parser.exit(1, str(exc) + "\n")
        parser.exit(1, "Unexpected record shape. Check the current API contract.\n")


if __name__ == "__main__":
    main()
