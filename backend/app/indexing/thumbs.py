"""Reads each original once and keeps two smaller copies; later stages use those."""

import os
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from app.config import get_settings

register_heif_opener()
Image.MAX_IMAGE_PIXELS = 150_000_000  # Pillow refuses pictures over twice this size
SIZES = {"thumb": 512, "large": 1600}
TAKEN_TAGS = ((0x8769, 0x9003), (None, 0x0132))  # original date, then file date


def copy_path(photo_id: int, size: str) -> Path:
    return get_settings().data_dir / "copies" / f"{photo_id}-{size}.webp"


def open_copy(photo_id: int, size: str = "large") -> Image.Image:
    with Image.open(copy_path(photo_id, size)) as im:
        return im.convert("RGB")


def taken_at(im: Image.Image) -> str | None:
    exif = im.getexif()
    for block, tag in TAKEN_TAGS:
        value = (exif.get_ifd(block) if block else exif).get(tag)
        try:
            return datetime.strptime(str(value).strip("\0 "), "%Y:%m:%d %H:%M:%S").isoformat()
        except ValueError:
            continue
    return None


def make_copies(source: Path, photo_id: int) -> tuple[int, int, str | None]:
    """Width, height and date of the picture, after saving its copies."""
    with Image.open(source) as original:
        taken = taken_at(original)
        im = ImageOps.exif_transpose(original)
        if im.has_transparency_data:
            rgba = im.convert("RGBA")
            im = Image.new("RGB", im.size, "white")
            im.paste(rgba, mask=rgba.getchannel("A"))
        im = im.convert("RGB")
    width, height = im.size
    for size, side in sorted(SIZES.items(), key=lambda s: -s[1]):
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
        target = copy_path(photo_id, size)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        im.save(part, "WEBP", quality=82, method=3)
        os.replace(part, target)
    return width, height, taken
