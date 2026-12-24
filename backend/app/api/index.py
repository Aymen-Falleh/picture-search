import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from app.db import connect

router = APIRouter(prefix="/api/index", tags=["index"])


def status(request: Request) -> dict:
    with connect() as db:
        photos = db.execute("SELECT count(*) FROM photos WHERE missing = 0").fetchone()[0]
        ready = db.execute(
            "SELECT count(*) FROM embeddings e JOIN photos p ON p.id = e.photo_id "
            "WHERE p.missing = 0"
        ).fetchone()[0]
        finished = db.execute(
            "SELECT s.stage, count(*) FROM stages s JOIN photos p ON p.id = s.photo_id "
            "WHERE p.missing = 0 AND s.error IS NULL GROUP BY s.stage"
        ).fetchall()
    return {
        **asdict(request.app.state.indexer.progress),
        "photos": photos,
        "ready": ready,
        "finished": {stage: count for stage, count in finished},
    }


@router.get("")
def get_status(request: Request) -> dict:
    return status(request)


@router.post("/start")
def start(request: Request) -> dict:
    return {"started": request.app.state.indexer.start()}


@router.post("/pause")
def pause(request: Request) -> dict:
    request.app.state.indexer.pause(timeout=10)
    return status(request)


@router.get("/errors")
def errors() -> list[dict]:
    with connect() as db:
        return [
            dict(r)
            for r in db.execute(
                "SELECT p.id, p.path, s.stage, s.error FROM stages s "
                "JOIN photos p ON p.id = s.photo_id "
                "WHERE s.error IS NOT NULL AND p.missing = 0 ORDER BY p.path"
            )
        ]


@router.get("/events")
async def events(request: Request) -> StreamingResponse:
    async def stream() -> AsyncIterator[str]:
        last, quiet = None, 0
        while not await request.is_disconnected():
            now = await asyncio.to_thread(status, request)
            if now != last:
                last, quiet = now, 0
                yield f"data: {json.dumps(now)}\n\n"
            elif (quiet := quiet + 1) >= 30:
                quiet = 0
                yield ": still here\n\n"
            await asyncio.sleep(0.5)

    return StreamingResponse(stream(), media_type="text/event-stream")
