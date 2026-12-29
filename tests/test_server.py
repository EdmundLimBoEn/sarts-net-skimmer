import asyncio
from datetime import UTC, datetime

import httpx
import numpy as np

from skimmer.audio import RATE, wav
from skimmer.pipeline import Over
from skimmer.server import Session, application

START = datetime(2026, 12, 31, 16, 0, tzinfo=UTC)
OVER = Over(5, 1, "testing", [], 0.5, wav(np.ones(RATE)))


def test_purge_and_expiry(monkeypatch):
    session = Session(START, False, 10)
    monkeypatch.setattr("skimmer.server.monotonic", lambda: 1)
    session.add(OVER)
    monkeypatch.setattr("skimmer.server.monotonic", lambda: 11)
    session.add(OVER)
    session.expire()
    assert session.rows[0]["peaks"] == []
    assert set(session.clips) == {1}
    session.purge()
    session.add(OVER)
    assert not session.clips
    assert all(not row["peaks"] for row in session.rows)


def test_publication_and_shutdown(tmp_path, monkeypatch):
    (tmp_path / "dist").mkdir()
    monkeypatch.chdir(tmp_path)
    session = Session(START, False, None)
    app = application(session, iter([OVER]))

    async def check():
        async with (
            app.router.lifespan_context(app),
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test"
            ) as client,
        ):
            async with asyncio.timeout(3):
                while session.status == "processing":
                    await asyncio.sleep(0.01)
            data = (await client.get("/api/log")).json()
            assert data["status"] == "complete"
            assert data["rows"][0]["time"] == "2027-01-01T00:00:05+08:00"
            path = f"/audio/{session.id}/0.wav"
            assert (await client.get("/audio/stale/0.wav")).status_code == 404
            assert (await client.post(path)).status_code == 405
            clip = await client.get(path)
            assert clip.content == OVER.clip
            assert clip.headers["cache-control"] == "no-store"
        assert not session.clips

    asyncio.run(check())
