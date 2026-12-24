import asyncio
import json
from collections.abc import AsyncIterator
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.db import connect
from app.indexing.pipeline import STOPPED
from app.indexing.scan import forget_missing
from app.people import assign

router = APIRouter(prefix="/api/index", tags=["index"])


def status(request: Request) -> dict:
    with connect() as db:
        photos = db.execute("SELECT count(*) FROM photos WHERE missing = 0").fetchone()[0]
        missing = db.execute("SELECT count(*) FROM photos WHERE missing = 1").fetchone()[0]
        ready = db.execute(
            "SELECT count(*) FROM embeddings e JOIN photos p ON p.id = e.photo_id "
            "WHERE p.missing = 0"
        ).fetchone()[0]
        finished = db.execute(
            "SELECT s.stage, count(*) FROM stages s JOIN photos p ON p.id = s.photo_id "
            "WHERE p.missing = 0 AND s.error IS NULL GROUP BY s.stage"
        ).fetchall()
    progress = asdict(request.app.state.indexer.progress)
    progress["unreadable"] = len(progress["unreadable"])
    return {
        **progress,
        "missing": missing,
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


@router.delete("/missing")
def forget(request: Request) -> dict:
    """Forgets pictures that are no longer in the folder, with their faces and words."""
    if request.app.state.indexer.progress.state == "running":
        raise HTTPException(409, "Pause the indexing first")
    count = forget_missing()
    assign()
    return {"forgotten": count}


@router.get("/errors")
def errors(request: Request) -> list[dict]:
    unusable = [
        {"id": -n, "path": path, "stage": "scan", "error": "This file could not be opened"}
        for n, path in enumerate(request.app.state.indexer.progress.unreadable, 1)
    ]
    with connect() as db:
        return unusable + [
            dict(r)
            for r in db.execute(
                "SELECT p.id, p.path, s.stage, s.error FROM stages s "
                "JOIN photos p ON p.id = s.photo_id "
                "WHERE s.error IS NOT NULL AND s.error != ? AND p.missing = 0 ORDER BY p.path",
                (STOPPED,),  # still being read, or tried again at the next start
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
