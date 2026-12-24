import threading

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app.space import sheet_file, sheets

router = APIRouter(prefix="/api/space", tags=["space"])
_making = threading.Lock()


@router.get("")
def space(request: Request) -> dict:
    vectors = request.app.state.search.library.vectors()
    return {**request.app.state.space.places(vectors), **sheets()}


@router.get("/sheets/{key}")
def sheet(key: str) -> FileResponse:
    with _making:  # one at a time: each needs about 15 MB while it is made
        path = sheet_file(key)
    if path is None:
        raise HTTPException(404, "The library changed. Load the space again")
    forever = "private, max-age=31536000, immutable"
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": forever})
