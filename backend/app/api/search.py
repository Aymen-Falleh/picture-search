from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.api.uploads import read_picture

router = APIRouter(prefix="/api", tags=["search"])


class Query(BaseModel):
    text: str = Field(default="", max_length=300)
    # Left out: names are read from the text. Given (even empty): used exactly as they are.
    subjects: list[int] | None = Field(default=None, max_length=20)
    mode: Literal["together", "any", "only"] = "together"


@router.post("/search")
def by_words(query: Query, request: Request) -> dict:
    if not query.text.strip() and not query.subjects:
        raise HTTPException(422, "Type something or choose someone")
    return request.app.state.search.ask(query.text, query.subjects, query.mode)


@router.post("/search/image")
def by_example(
    request: Request,
    file: Annotated[UploadFile, File()],
    text: Annotated[str, Form(max_length=300)] = "",
) -> dict:
    """The example picture is only used for this search. It is not saved."""
    service = request.app.state.search
    return service.search(text=text, example=service.models.image(read_picture(file)))


@router.get("/photos/{photo_id}/similar")
def similar(photo_id: int, request: Request) -> dict:
    found = request.app.state.search.similar(photo_id)
    if found is None:
        raise HTTPException(404, "Picture not found")
    return found
