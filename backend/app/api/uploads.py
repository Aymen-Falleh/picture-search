import io

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from app.indexing.thumbs import open_picture

MAX_UPLOAD = 40 * 1024 * 1024


def read_picture(file: UploadFile) -> Image.Image:
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "That picture is too large (the limit is 40 MB)")
    try:
        return open_picture(io.BytesIO(data), 1600)
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as e:
        raise HTTPException(415, "That file could not be read as a picture") from e
