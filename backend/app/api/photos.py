from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.db import connect
from app.indexing.thumbs import copy_path

router = APIRouter(prefix="/api/photos", tags=["photos"])


@router.get("/{photo_id}")
def photo(photo_id: int) -> dict:
    with connect() as db:
        row = db.execute(
            "SELECT id, path, width, height, taken_at FROM photos WHERE id = ? AND missing = 0",
            (photo_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(404, "Picture not found")
    return dict(row)


@router.get("/{photo_id}/image")
def image(photo_id: int, size: Literal["thumb", "large"] = "thumb") -> FileResponse:
    photo(photo_id)
    path = copy_path(photo_id, size)
    if not path.exists():
        raise HTTPException(404, "This picture is not ready yet")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "no-cache"})
