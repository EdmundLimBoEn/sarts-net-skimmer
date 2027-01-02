import asyncio
import signal
import sys
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timedelta
from time import monotonic
from uuid import uuid4
from zoneinfo import ZoneInfo

import numpy as np
from starlette.applications import Starlette
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from .calls import fragments, resolve
from .pipeline import Over

SGT = ZoneInfo("Asia/Singapore")


class Session:
    def __init__(self, start: datetime, demo: bool, retain_seconds: int | None):
        self.start = start.astimezone(SGT)
        self.demo = demo
        self.retain_seconds = retain_seconds
        self.id = uuid4().hex
        self.rows = []
        self.live = None
        self.seen = set()
        self.spoken = {}
        self.clips = {}
        self.purged = False
        self.status = "processing"

    def add(self, over: Over):
        index = len(self.rows)
        peaks = []
        if not self.purged and not self.live and over.clip:
            samples = np.frombuffer(over.clip, dtype="<i2", offset=44).astype(float)
            peaks = [
                float(np.abs(chunk).max(initial=0))
                for chunk in np.array_split(samples, 48)
            ]
            maximum = max(1, max(peaks))
            peaks = [round(100 * p / maximum) for p in peaks]
            self.clips[index] = (monotonic(), over.clip)
        self.rows.append(
            {
                "time": (self.start + timedelta(seconds=over.start)).isoformat(),
                "text": over.text,
                "network": over.network,
                "calls": [asdict(c) for c in over.calls],
                "duration": over.duration,
                "peaks": peaks,
            }
        )

        if over.network and not over.network.get("flag"):
            partials = fragments(over.text)
            if not over.calls and not partials:
                return
            self.spoken[index] = over.calls, partials
            previous = len(self.seen)
            self.seen.update(hit.call for hit in over.calls)
            # Revisit earlier guesses when a new call completes or disambiguates one.
            for i in self.spoken if len(self.seen) != previous else [index]:
                row = self.rows[i]
                hits = resolve(*self.spoken[i], self.seen)
                row["calls"] = [asdict(hit) for hit in hits]
                network = row["network"]
                if network["status"] in ("bridge", "speech"):
                    network["primary"] = hits[0].call if len(hits) == 1 else ""
                elif not hits:
                    network["status"] = "network"
                else:
                    network["status"] = (
                        "confirmed"
                        if any(h.call == network["call"] for h in hits)
                        else "different"
                    )

    def purge(self):
        self.purged = True
        self.clips.clear()
        for row in self.rows:
            row["peaks"] = []

    def expire(self):
        if self.retain_seconds is not None:
            cutoff = monotonic() - self.retain_seconds
            for index, (added, _) in list(self.clips.items()):
                if added <= cutoff:
                    del self.clips[index]
                    self.rows[index]["peaks"] = []

    async def log(self, request: Request):
        self.expire()
        return JSONResponse(
            {
                "session": self.id,
                "demo": self.demo,
                "live": self.live,
                "status": self.status,
                "rows": self.rows,
            }
        )

    async def audio(self, request: Request):
        self.expire()
        entry = self.clips.get(request.path_params["index"])
        if not entry or request.path_params["session"] != self.id:
            return Response(status_code=404)
        return Response(entry[1], media_type="audio/wav")


def application(session: Session, iterable):
    async def process():
        try:
            if session.live:
                async for over in iterable:
                    session.start = datetime.fromtimestamp(
                        session.live["stats"]["started"], SGT
                    )
                    session.add(over)
            else:
                while (
                    over := await asyncio.to_thread(next, iterable, None)
                ) is not None:
                    session.add(over)
                    del over
            session.status = "complete"
        except Exception as error:  # noqa: BLE001 - hide upstream exception bodies from logs
            session.status = "failed"
            print(f"Processing stopped ({type(error).__name__}).", file=sys.stderr)

    async def cleanup():
        while True:
            await asyncio.sleep(1)
            session.expire()

    @asynccontextmanager
    async def lifespan(app):
        loop = asyncio.get_running_loop()
        loop.add_signal_handler(signal.SIGUSR1, session.purge)
        tasks = [asyncio.create_task(process()), asyncio.create_task(cleanup())]
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            session.purge()
            loop.remove_signal_handler(signal.SIGUSR1)

    async def index(request):
        return FileResponse("web/index.html")

    app = Starlette(
        lifespan=lifespan,
        routes=[
            Route("/", index),
            Route("/api/log", session.log),
            Route("/audio/{session}/{index:int}.wav", session.audio),
            Mount("/assets", StaticFiles(directory="dist")),
        ],
    )

    async def headers(request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; font-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"
        )
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=headers)
    return app
