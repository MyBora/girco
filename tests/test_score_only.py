import json
from argparse import Namespace
from pathlib import Path

import httpx
import pytest

from agent.adapters.sandbox import Sandbox
from agent.config import Settings
from agent.core.compliance import Blocked
from agent.runtime import main
from agent.runtime.store import Store


@pytest.mark.parametrize("kind,run,success", [("dev", "test-run", True), ("hidden", "test-run", False),
                                            ("dev", "different-run", False)])
async def test_score_only_is_bound_to_dev_run(tmp_path, monkeypatch, kind, run, success):
    writes = []

    def handler(request):
        path = request.url.path.removeprefix("/api/v1/")
        if request.method == "GET" and path in {"me", "runs/current"}:
            return httpx.Response(200, json={"run_id": run, "kind": kind})
        writes.append(path)
        assert path == "dev/evaluate" and request.method == "POST"
        assert json.loads(request.content) == {"agent_version": "frozen"}
        return httpx.Response(200, json={"run_id": run, "results": []})

    monkeypatch.setattr(main, "ROOT", tmp_path)
    monkeypatch.setattr(Settings, "load", lambda: Settings(sandbox_key="test", version="frozen"))
    monkeypatch.setattr(main, "Sandbox", lambda *a, **kw: Sandbox(*a, **kw, transport=httpx.MockTransport(handler)))
    args = Namespace(live_dev=True, live_hidden=False, score_only=True, expect_run="test-run")
    store = Store(tmp_path / "store.sqlite")
    try:
        if success:
            result = await main.execute(args, store)
            assert writes == ["dev/evaluate"]
            assert json.loads(Path(result["scores"]).read_text())["all"]["run_id"] == "test-run"
        else:
            with pytest.raises(Blocked):
                await main.execute(args, store)
            assert writes == []
    finally:
        store.close()
