import io

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

import app.indexing.thumbs  # noqa: F401  (HEIC support and picture size limit)

MAX_UPLOAD = 40 * 1024 * 1024


def read_picture(file: UploadFile) -> Image.Image:
    data = file.file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "That picture is too large (the limit is 40 MB)")
    try:
        with Image.open(io.BytesIO(data)) as im:
            return ImageOps.exif_transpose(im).convert("RGB")
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as e:
        raise HTTPException(415, "That file could not be read as a picture") from e
