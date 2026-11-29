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
        assert '<b>1</b><span>Ekibe devir' in html and '<b>0</b><span>Doğrulanan satış' in html
        assert html.count('data-status="Sipariş kaydı doğrulanmalı"') == 2
        assert "&lt;img onerror" in html and "<img onerror" not in html
        assert db.db.total_changes == changes and len(world.calls) == calls
        assert "OTHER_RUN" in render(db.db, "other")
        assert "Son müşteri mesajı" in html and 'href="#kayit-lead_014"' in html
        assert '<small class="due">Takip zamanı' in html
        db.clock(worker.api.run, "mock", "2027-01-01T00:00:00+00:00")
        assert '<small class="due">Takip süresi geçti' in render(db.db, worker.api.run)
        assert 'data-initial-view="sunum"' in render(db.db, worker.api.run, presentation=True)
