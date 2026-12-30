from datetime import datetime, timezone
from contextlib import asynccontextmanager
import asyncio
from imports import preview
from fastapi.responses import JSONResponse
from fastapi import FastAPI, Query
from typing import Annotated
from fastapi.staticfiles import StaticFiles
import monitor
import engine
from engine import (
    Purchase,
    Plan,
    Trip,
    Saved,
    Statement,
    compare,
    wallet,
    travel,
    partners,
    cards,
    cards_by_name,
    evaluate,
)
from errors import InputError
from storage import cached, wallets, save_wallet


async def daily():
    while True:
        data = monitor.read()
        latest = max(
            (item["checked"] for item in data.values()),
            default="2000-01-01T00:00:00+00:00",
        )
        delay = (
            86400
            - (
                datetime.now(timezone.utc) - datetime.fromisoformat(latest)
            ).total_seconds()
        )
        await asyncio.sleep(max(0, delay))
        try:
            await asyncio.to_thread(monitor.scan)
        except OSError:
            await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app):
    task = asyncio.create_task(daily())
    try:
        yield
    finally:
        task.cancel()


app = FastAPI(lifespan=lifespan)


@app.get("/api/reviews")
def reviews():
    return {
        k: {
            key: v
            for key, v in item.items()
            if key in ("status", "added", "removed", "checked")
        }
        for k, item in monitor.read().items()
    }


app.post("/api/import")(preview)
app.get("/api/wallets")(wallets)
app.get("/api/cards")(wallet)
app.post("/api/compare")(compare)
app.get("/api/travel")(partners)
app.post("/api/travel")(travel)


@app.exception_handler(InputError)
async def input_error(request, exc):
    return JSONResponse(
        {"detail": exc.detail},
        status_code=exc.status_code,
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/simulate")
def simulate(
    history: list[Purchase], included: Annotated[list[str] | None, Query()] = None
):
    return engine.simulate(history, included)


@app.post("/api/reconcile")
def reconcile(s: Statement):
    report = engine.reconcile(s)
    return JSONResponse(report, headers={"Cache-Control": "no-store"})


@app.put("/api/wallets")
def save(s: Saved):
    s.candidates()
    return save_wallet(
        s.name, s.version, s.model_dump(mode="json", exclude={"name", "version"})
    )


@app.post("/api/optimize")
def plan(s: Plan):
    return engine.plan(s, cached)


@app.post("/api/insights")
def insights(s: Plan):
    return engine.insights(s, cached)


app.mount("/", StaticFiles(directory="dist", html=True, check_dir=False))
