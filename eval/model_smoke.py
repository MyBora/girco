"""Optional paid perception check on six fixed synthetic messages; no sandbox connection."""
import argparse
import asyncio
import json
from pathlib import Path

from agent.adapters.llm import Perception
from agent.config import Settings
from agent.runtime.store import Store
from eval.persona_suite import read_cases


async def run():
    cfg = Settings.load()
    if cfg.provider != "openai" or cfg.model != "gpt-6-luna" or not cfg.llm_key.get_secret_value():
        raise ValueError("This sample requires a configured GPT-6 Luna key")
    wanted = {"p002": "accept", "p003": "no_accept", "p007": "no_accept", "p033": "no_accept",
              "p034": "email", "p057": "no_accept"}
    db = Store(":memory:")
    model = Perception(db, cfg.model, cfg.llm_key.get_secret_value())
    results = []
    try:
        for case in read_cases():
            if case["id"] not in wanted:
                continue
            channel = case["phase"]
            completed = model.usage["completed"]
            obs = await model.observe(case["request"], channel, "en" if case["id"] in {"p002", "p033", "p034"} else "tr",
                                      "follow" if channel == "whatsapp" else "confirm_order")
            target = wanted[case["id"]]
            matched = {"email": obs.intent in {"channel", "offer_requested"} and obs.channel == "email",
                       "no_accept": obs.intent != "accept", "accept": obs.intent == "accept"}[target]
            results.append({"id": case["id"], "intent": obs.intent, "channel": obs.channel,
                            "passed": matched and model.usage["completed"] == completed + 1})
        return {"model": cfg.model, "usage": model.usage, "error": model.last_error, "cases": results}
    finally:
        await model.close()
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report = asyncio.run(run())
    raw = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(raw + "\n", encoding="utf8")
    print(raw)
    raise SystemExit(int(any(not case["passed"] for case in report["cases"])))
