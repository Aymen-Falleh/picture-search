import io
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

import app.indexing.thumbs  # noqa: F401  (HEIC support and picture size limit)

router = APIRouter(prefix="/api", tags=["search"])
MAX_UPLOAD = 40 * 1024 * 1024


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=300)


@router.post("/search")
def by_words(query: Query, request: Request) -> dict:
    return request.app.state.search.search(text=query.text)


@router.post("/search/image")
def by_example(
    request: Request,
    file: Annotated[UploadFile, File()],
    text: Annotated[str, Form(max_length=300)] = "",
) -> dict:
    """The example picture is only used for this search. It is not saved."""
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "That picture is too large (the limit is 40 MB)")
    try:
        with Image.open(io.BytesIO(data)) as im:
            image = ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        raise HTTPException(415, "That file could not be read as a picture") from e
    service = request.app.state.search
    return service.search(text=text, example=service.models.image(image))


@router.get("/photos/{photo_id}/similar")
def similar(photo_id: int, request: Request) -> dict:
    found = request.app.state.search.similar(photo_id)
    if found is None:
        raise HTTPException(404, "Picture not found")
    return found
