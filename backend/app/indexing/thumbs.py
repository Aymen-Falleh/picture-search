"""Reads each original once and keeps two smaller copies; later stages use those."""

import os
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from app.config import get_settings

register_heif_opener()
Image.MAX_IMAGE_PIXELS = None  # checked below, before anything is decoded
FORMATS = ("JPEG", "PNG", "WEBP", "HEIF")
# JPEG can be read at a fraction of its size; the others need all their pixels in memory.
MOST_PIXELS = {"JPEG": 260_000_000, "MPO": 260_000_000}
MOST_PIXELS_OTHERS = 120_000_000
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


def open_picture(source: Path | BinaryIO, side: int) -> Image.Image:
    """An upright RGB picture of at least `side` pixels, if it has them, using little memory."""
    im = Image.open(source, formats=FORMATS)
    if im.width * im.height > MOST_PIXELS.get(im.format, MOST_PIXELS_OTHERS):
        millions = round(im.width * im.height / 1e6)
        im.close()
        raise ValueError(f"This picture is too large to read ({millions} megapixels)")
    im.draft("RGB", (side * 2, side * 2))
    ImageOps.exif_transpose(im, in_place=True)
    if im.has_transparency_data:
        im.thumbnail((side * 2, side * 2), Image.Resampling.BOX)
        rgba = im.convert("RGBA")
        im = Image.new("RGB", rgba.size, "white")
        im.paste(rgba, mask=rgba.getchannel("A"))
    return im if im.mode == "RGB" else im.convert("RGB")


def upright_size(im: Image.Image) -> tuple[int, int]:
    turned = im.getexif().get(0x0112, 1) in (5, 6, 7, 8)
    return (im.height, im.width) if turned else im.size


def delete_copies(photo_id: int) -> None:
    for size in SIZES:
        copy_path(photo_id, size).unlink(missing_ok=True)


def make_copies(source: Path, photo_id: int) -> tuple[int, int, str | None]:
    """Width, height and date of the picture, after saving its copies."""
    with Image.open(source, formats=FORMATS) as original:
        taken = taken_at(original)
        width, height = upright_size(original)
    im = open_picture(source, max(SIZES.values()))
    for size, side in sorted(SIZES.items(), key=lambda s: -s[1]):
        im.thumbnail((side, side), Image.Resampling.LANCZOS)
        target = copy_path(photo_id, size)
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_suffix(".part")
        im.save(part, "WEBP", quality=82, method=3)
        os.replace(part, target)
    return width, height, taken
