from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.db import connect
from app.indexing.thumbs import copy_path

router = APIRouter(prefix="/api/photos", tags=["photos"])


@router.get("")
def every_photo() -> list[dict]:
    """Pictures ready to be shown, in folder order."""
    with connect() as db:
        rows = db.execute(
            "SELECT id, path, width, height FROM photos "
            "WHERE missing = 0 AND width IS NOT NULL ORDER BY path"
        ).fetchall()
    return [dict(r) for r in rows]


@router.get("/{photo_id}")
def photo(photo_id: int) -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT id, path, width, height, taken_at FROM photos WHERE id = ? AND missing = 0",
            (photo_id,),
        ).fetchone()
        if row is None:
            raise HTTPException(404, "Picture not found")
        found = db.execute(
            "SELECT id, kind, x, y, w, h, subject_id, confirmed, similarity "
            "FROM sightings WHERE photo_id = ? AND dismissed = 0 ORDER BY x",
            (photo_id,),
        ).fetchall()
        text = db.execute("SELECT text FROM ocr WHERE rowid = ?", (photo_id,)).fetchone()
    return {
        **dict(row),
        "text": text["text"] if text else "",
        "sightings": [dict(s) for s in found],
    }


@router.get("/{photo_id}/image")
def image(photo_id: int, size: Literal["thumb", "large"] = "thumb") -> FileResponse:
    photo(photo_id)
    path = copy_path(photo_id, size)
    if not path.exists():
        raise HTTPException(404, "This picture is not ready yet")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "no-cache"})
