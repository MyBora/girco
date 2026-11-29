from hypothesis import given, strategies as st
import pytest

from agent.config import Settings
from agent.core.idempotency import key
from agent.runtime.limiter import AdaptiveLimiter
from agent.runtime.store import Store


@given(st.text(), st.text())
def test_deterministic_key_is_scoped(a, b):
    assert key("run", a, "confirm", b) == key("run", a, "confirm", b)
    assert key("run", a, "confirm", b) != key("other", a, "confirm", b)


def test_durable_intent_and_run_isolation(tmp_path):
    path = tmp_path / "state.db"
    db = Store(path)
    db.save("a", "elif", {"order": 1}, "confirmed")
    assert db.prepare("k", "POST", "/x", {}) is None
    db.finish("k", {"order": 1})
    db.close()
    db = Store(path)
    assert db.state("b", "elif") == {}
    assert db.prepare("k", "POST", "/x", {}) == {"order": 1}
    with pytest.raises(ValueError):
        db.prepare("k", "POST", "/x", {"different": 1})
    db.close()


def test_env_origin_and_secret_repr(tmp_path, monkeypatch):
    monkeypatch.delenv("SANDBOX_API_BASE_URL", raising=False)
    monkeypatch.delenv("SANDBOX_API_KEY", raising=False)
    monkeypatch.delenv("ATLAS_SANDBOX_API_KEY", raising=False)
    p = tmp_path / "config"
    p.write_text("SANDBOX_API_KEY=test-secret")
    assert Settings.load(p).sandbox_key.get_secret_value() == "test-secret"
    assert "test-secret" not in repr(Settings.load(p))
    p.write_text("ATLAS_SANDBOX_API_KEY=atlas-example")
    assert Settings.load(p).sandbox_key.get_secret_value() == "atlas-example"
    p.write_text("SANDBOX_API_BASE_URL=https://example.org/")
    with pytest.raises(ValueError):
        Settings.load(p)


def test_limiter_reduces_and_recovers():
    limiter = AdaptiveLimiter()
    limiter.observe(True)
    assert limiter.limit == 2
    limiter.observe()
    limiter.observe()
    assert limiter.limit == 3
