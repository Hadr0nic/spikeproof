"""HTTP and WebSocket interface. Run: uvicorn spikeproof.api:create_app --factory"""

import asyncio
import logging
import os
import time
from contextlib import asynccontextmanager, suppress
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .models import Event
from .pipeline import MAX_CLOCK_SKEW, TICK, Monitor
from .storage import Storage

log = logging.getLogger("spikeproof")
DASHBOARD = Path(__file__).with_name("dashboard.html")


class EventIn(BaseModel):
    source: str = Field(min_length=1, max_length=100, pattern=r"\S")
    value: float = Field(default=1.0, ge=0, allow_inf_nan=False)
    timestamp: float | None = Field(default=None, allow_inf_nan=False)


async def broadcast(clients: set[WebSocket], message: dict) -> None:
    async def send(ws: WebSocket) -> None:
        try:
            await asyncio.wait_for(ws.send_json(message), timeout=1)
        except Exception:
            clients.discard(ws)  # gone, or too slow

    await asyncio.gather(*(send(ws) for ws in list(clients)))


async def tick_forever(monitor: Monitor, clients: set, interval: float) -> None:
    while True:
        await asyncio.sleep(interval)
        try:
            status = monitor.tick(time.time())
            await broadcast(clients, asdict(status))
        except Exception:
            log.exception("tick failed")  # keep monitoring


def create_app(db_path: str | None = None, tick: float = TICK) -> FastAPI:
    clients: set[WebSocket] = set()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        storage = Storage(db_path or os.getenv("SPIKEPROOF_DB", "spikeproof.db"))
        app.state.monitor = Monitor(storage)
        task = asyncio.create_task(tick_forever(app.state.monitor, clients, tick))
        yield
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task
        app.state.monitor.flush()  # save what is still buffered
        storage.close()

    app = FastAPI(title="Spikeproof", lifespan=lifespan)

    # Handlers are async so that all Monitor calls run on one event loop

    @app.get("/", include_in_schema=False)
    async def dashboard():
        return FileResponse(DASHBOARD)

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.post("/events", status_code=202)
    async def ingest(events: list[EventIn]):
        if len(events) > 1000:
            raise HTTPException(413, "at most 1000 events per request")
        now = time.time()
        batch = [
            Event(now if e.timestamp is None else e.timestamp, e.source, e.value)
            for e in events
        ]
        # Check everything first, so a bad batch is rejected as a whole
        if any(e.timestamp > now + MAX_CLOCK_SKEW for e in batch):
            raise HTTPException(422, "timestamp is too far in the future")
        for event in batch:
            app.state.monitor.ingest(event, now)
        return {"accepted": len(batch)}

    @app.get("/summary")
    async def summary():
        return asdict(app.state.monitor.storage.summary())

    @app.get("/bursts")
    async def bursts(limit: int = Query(50, ge=1, le=500)):
        return [asdict(b) for b in app.state.monitor.storage.recent_bursts(limit)]

    @app.websocket("/ws")
    async def live(ws: WebSocket):
        await ws.accept()
        clients.add(ws)
        try:
            while True:
                await ws.receive_text()  # notices when the client leaves
        except WebSocketDisconnect:
            pass
        finally:
            clients.discard(ws)

    return app
