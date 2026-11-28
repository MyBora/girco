import pytest

from agent.runtime.crm_view import export, render
from test_m2 import elif_actor, setup


async def test_team_snapshot_is_scoped_escaped_and_read_only(tmp_path):
    path = tmp_path / "snapshot.sqlite"
    target = tmp_path / "view.html"
    async with setup(path) as (world, worker):
        world.email_reply = "Bir insanla konuşmak istiyorum. <img onerror=alert(1)>"
        await elif_actor(worker).run()
        db = worker.api.store
        db.clock("other", "dev", "2026-11-28T01:00:00Z")
        db.profiles("other", [worker.leads["lead_014"].model_copy(update={"name": "OTHER_RUN"})])
        with pytest.raises(ValueError, match="--run"):
            export(path, target)
        calls = len(world.calls)
        changes = db.db.total_changes
        export(path, target, worker.api.run)
        html = target.read_text(encoding="utf8")
        assert "OTHER_RUN" not in html and html.count("<details ") == 24
        assert '<b>1</b>İnsana devir' in html and '<b>0</b>Bu çalıştırmada satış' in html
        assert html.count('data-status="Başlangıçta biletli"') == 2
        assert "&lt;img onerror" in html and "<img onerror" not in html
        assert db.db.total_changes == changes and len(world.calls) == calls
        assert "OTHER_RUN" in render(db.db, "other")
