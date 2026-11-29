"""Run from the repository root. Mock is the default transport."""
import argparse
import asyncio
from datetime import datetime, timezone
import json
import subprocess
from pathlib import Path

from filelock import FileLock, Timeout

from agent.adapters.llm import Perception
from agent.adapters.mock_sandbox import MockSandbox
from agent.adapters.sandbox import Sandbox, SandboxError
from agent.config import ROOT, Settings
from agent.core.compliance import OPEN_SCENARIOS, Blocked, require
from agent.runtime.actor import Journey, bootstrap, pages
from agent.runtime.store import Store
from agent.runtime.worker import Worker


def evaluation_version(configured):
    if configured not in {"", "dev"}:
        return configured
    try:
        return subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], cwd=ROOT,
                                       stderr=subprocess.DEVNULL, text=True, timeout=3).strip()
    except (OSError, subprocess.SubprocessError):
        return configured or "dev"


async def record_evaluation(api, cfg, scenarios, metadata):
    version = evaluation_version(cfg.version)
    round_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    reports = {}
    for scenario in scenarios:
        report = await api.evaluate(scenario, version, round_id)
        require(report.get("run_id") == api.run, "Evaluation belongs to another run")
        reports[scenario or "all"] = report
    folder = ROOT / "eval" / "rounds" / round_id
    folder.mkdir(parents=True)
    run = {"source": "organizer_testing_lab", "run_id": api.run, "agent_version": version,
           "round": round_id, "scenarios": list(reports), **metadata}
    (folder / "run.json").write_text(json.dumps(run, indent=2), encoding="utf8")
    path = folder / "scores.json"
    path.write_text(json.dumps(reports, indent=2), encoding="utf8")
    return str(path)


async def execute(args, db):
    cfg = Settings.load()
    live = args.live_dev or args.live_hidden
    expected_kind = "hidden" if args.live_hidden else "dev"
    if live and not cfg.sandbox_key.get_secret_value():
        raise ValueError("Set SANDBOX_API_KEY locally for an authorized sandbox run.")
    if args.score_only:
        api = Sandbox(cfg.sandbox_key.get_secret_value(), db, expected_kind="dev")
        try:
            api.run = args.expect_run
            identity = await api.read("me")
            current = api.verify_run(await api.read("runs/current"))
            require(identity.get("run_id") == current, "Credential and current run differ")
            scores = await record_evaluation(api, cfg, (None,), {"mode": "score_only"})
            return {"run_id": current, "scores": scores}
        finally:
            await api.close()
    world = None if live else MockSandbox(db.db)
    if args.with_llm and not cfg.llm_key.get_secret_value():
        raise ValueError("Set LLM_API_KEY locally for --with-llm.")
    use_model = bool((args.with_llm or args.live_dev) and cfg.llm_key.get_secret_value())
    if use_model and cfg.provider != "openai":
        raise ValueError("M1 implements the OpenAI structured-output adapter; set LLM_PROVIDER=openai.")
    model = Perception(db, cfg.model, cfg.llm_key.get_secret_value() if use_model else "")
    api = Sandbox(cfg.sandbox_key.get_secret_value() if live else "mock",
                  db, transport=world.transport if world else None, expected_kind=expected_kind,
                  travel_pilot=args.travel_pilot)
    try:
        scenario = None
        api.run = args.expect_run
        current = args.expect_run
        if args.open_scenario:
            current = api.verify_run(await api.read("runs/current"))
            matches = [s for s in await pages(api, "scenarios")
                       if s.get("id") == args.open_scenario and s.get("visibility") == "open"]
            require(len(matches) == 1 and matches[0].get("lead_id") == args.lead,
                    "Open scenario does not match the requested lead")
            scenario = matches[0]
        run, leads, tickets, campaigns = await bootstrap(api, expected_run=current,
                                                         only_lead=args.lead if scenario else None)
        result = {"environment": api.environment, "run_id": api.run, "kind": run["kind"],
                  "clock": run["clock"]["now"], "leads": len(leads), "tiers": len(tickets),
                  "perception": cfg.model if use_model else "local"}
        if args.check:
            return result
        helper = cfg.dev_helper or world is not None
        if args.m2:
            worker = Worker(api, model, (run, leads, tickets, campaigns), helper, only_lead=args.lead)
            if args.watch:
                def report(progress):
                    entry = {"clock": worker.run["clock"]["now"], **progress}
                    if use_model:
                        entry["llm_usage"] = model.usage
                        entry["llm_error"] = model.last_error
                    print(json.dumps(entry), flush=True)
                await worker.watch(report)
            result.update(await worker.sweep())
        else:
            j = Journey(api, model, run, leads[args.lead or "lead_014"], tickets, campaigns, helper,
                        open_scenario=scenario)
            s = await j.run()
            result.update(stage=s["stage"], reason=s.get("terminal"), voice_turns=s["turns"],
                          messages=s["touches"], quote_id=(s.get("quote") or {}).get("quote_id"), order_id=s.get("order_id"))
        if args.evaluate:
            if not args.live_dev:
                raise ValueError("The organizer evaluator requires --live-dev.")
            scenarios = ("sc_05", "sc_07") if args.m2 else ("sc_02", "sc_13")
            if args.evaluate != "milestone":
                scenarios = (None if args.evaluate == "all" else args.evaluate,)
            result["scores"] = await record_evaluation(api, cfg, scenarios, {"perception": result["perception"]})
        if use_model:
            result["llm_usage"] = model.usage
            result["llm_error"] = model.last_error
        return result
    finally:
        await api.close()
        await model.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--score-only", action="store_true", help="Grade the named dev run without dispatching customers.")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--m1", action="store_true")
    mode.add_argument("--m2", action="store_true", help="Dispatch a sweep of eligible customers across all four ticket tiers.")
    parser.add_argument("--watch", action="store_true", help="Keep the M2 worker polling until interrupted.")
    parser.add_argument("--lead", help="Limit dispatch to one CRM lead (M1 defaults to lead_014).")
    parser.add_argument("--open-scenario", choices=OPEN_SCENARIOS,
                        help="Bind a single dev journey to a published test scenario for its matching --lead.")
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--live-dev", action="store_true", help="Connect to an authorized dev run.")
    target.add_argument("--live-hidden", action="store_true", help="Connect to an authorized hidden run without dev helpers.")
    parser.add_argument("--with-llm", action="store_true", help="Use the configured paid model even with the offline sandbox.")
    parser.add_argument("--db", type=Path)
    parser.add_argument("--travel-pilot", action="store_true",
                        help="Enable the approved hotel-answer comparison for new journeys in an authorized dev run. Mock enables it by default.")
    parser.add_argument("--evaluate", nargs="?", const="milestone", choices=("milestone", "all", *OPEN_SCENARIOS),
                        help="Score the milestone, one named open scenario, or all open scenarios in an authorized dev run.")
    parser.add_argument("--expect-run", help="Require the official dev run to match this ID before dispatch or evaluation.")
    args = parser.parse_args()
    if args.expect_run and not args.live_dev:
        parser.error("--expect-run requires --live-dev")
    if args.score_only and (not args.live_dev or not args.expect_run or args.evaluate or args.with_llm or args.lead or args.travel_pilot):
        parser.error("--score-only requires --live-dev --expect-run RUN_ID and takes no journey options")
    if args.open_scenario and not (args.live_dev and args.m1 and args.lead):
        parser.error("--open-scenario requires --live-dev --m1 and --lead")
    if args.travel_pilot and (args.live_hidden or args.check):
        parser.error("--travel-pilot requires a mock or dev journey")
    if args.watch and (not args.m2 or args.evaluate):
        parser.error("--watch requires --m2 without --evaluate")
    if args.evaluate and (args.check or not args.live_dev):
        parser.error("--evaluate requires --m1 or --m2 with --live-dev")
    if args.live_hidden:
        filename = "hidden.sqlite"
    elif args.live_dev:
        filename = "dev.sqlite"
    else:
        filename = "mock-llm.sqlite" if args.with_llm else "mock.sqlite"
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
    except KeyboardInterrupt:
        parser.exit(0, "Worker stopped. Progress is saved.\n")
    except Timeout:
        parser.exit(1, "Another agent is using this state database.\n")
    except (ValueError, KeyError, SandboxError) as exc:
        # Only controlled operational errors may be printed. A schema error may contain input data.
        if isinstance(exc, (Blocked, SandboxError)) or type(exc) is ValueError:
            parser.exit(1, str(exc) + "\n")
        parser.exit(1, "Unexpected record shape. Check the current API contract.\n")


if __name__ == "__main__":
    main()
