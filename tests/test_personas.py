"""Keep case-level gains and surface the six documented ticket-coverage gaps."""
import hashlib
import json
import sys

import pytest

from eval import persona_suite
from eval.persona_suite import CORPUS, exercise, read_cases


OPEN_TIER_CASES = {"p018", "p028", "p047", "p061", "p075", "p091"}


def test_frozen_cases_and_per_check_regression_gate(tmp_path, monkeypatch):
    reviewed = json.loads((CORPUS.parent / "rounds/persona-review/reviewed.json").read_text(encoding="utf8"))
    assert hashlib.sha256(CORPUS.read_text(encoding="utf8").encode()).hexdigest() == reviewed["corpus_sha256"]
    assert {r["id"] for r in reviewed["cases"] if r["failures"]} == OPEN_TIER_CASES
    # The total passing count is unchanged, but a new failure in an already failing case must stop release.
    old = {"total": 1, "passed": 0, "corpus_sha256": reviewed["corpus_sha256"],
           "cases": [{"id": "p018", "failures": ["requested_tier_served"]}]}
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps(old), encoding="utf8")
    async def regressed(split):
        return {**old, "cases": [{"id": "p018", "failures": ["requested_tier_served", "no_wrong_tier"]}]}
    monkeypatch.setattr(persona_suite, "run", regressed)
    monkeypatch.setattr(sys, "argv", ["persona_suite", "--compare", str(path)])
    with pytest.raises(SystemExit) as stopped:
        persona_suite.main()
    assert stopped.value.code == 1


@pytest.mark.parametrize("case", read_cases(), ids=lambda case: case["id"])
async def test_persona_business_outcome(case):
    row = await exercise(case)
    if case["id"] in OPEN_TIER_CASES and row["failures"] == ["requested_tier_served"]:
        pytest.xfail("Requested ticket flow has not shipped yet")
    assert not row["failures"], row
