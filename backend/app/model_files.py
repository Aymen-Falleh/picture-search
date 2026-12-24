"""Downloads the free models once into data/models. After that the app works offline."""

import hashlib
import os
import shutil
import threading
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings

HF = "https://huggingface.co/{repo}/resolve/main/{path}"


@dataclass(frozen=True)
class ModelFile:
    name: str
    repo: str
    path: str
    sha256: str


SIGLIP = "Xenova/siglip-base-patch16-224"
FILES = {
    f.name: f
    for f in (
        ModelFile(
            "siglip-vision-int8.onnx",
            SIGLIP,
            "onnx/vision_model_int8.onnx",
            "6d00762fcb4aef9bdee1b886fcccc7df466f9eae321e180f97d88e24fa13ac72",
        ),
        ModelFile(
            "siglip-text-int8.onnx",
            SIGLIP,
            "onnx/text_model_int8.onnx",
            "9cb5102160e2a2b90c0a999ed6c2b4090865c9d5aa08f09cd10993ad9b38bd5f",
        ),
        ModelFile(
            "siglip-tokenizer.json",
            SIGLIP,
            "tokenizer.json",
            "4a17c975210be5ab4c36b47d8dae4eefb866dbfb1e676e394aad85dc30a3ae08",
        ),
        ModelFile(
            "yunet.onnx",
            "opencv/face_detection_yunet",
            "face_detection_yunet_2023mar.onnx",
            "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
        ),
        ModelFile(
            "sface.onnx",
            "opencv/face_recognition_sface",
            "face_recognition_sface_2021dec.onnx",
            "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
        ),
        ModelFile(
            "yolox.onnx",
            "opencv/object_detection_yolox",
            "object_detection_yolox_2022nov.onnx",
            "c5c2d13e59ae883e6af3b45daea64af4833a4951c92d116ec270d9ddbe998063",
        ),
    )
}


_downloading = {name: threading.Lock() for name in FILES}


def ensure(name: str) -> Path:
    """Local path of a model, downloading it the first time. Continues a partial download."""
    target = get_settings().data_dir / "models" / name
    if not target.exists():
        with _downloading[name]:  # a search and the indexer can want the same model at once
            if not target.exists():
                _download(FILES[name], target)
    return target


def _download(spec: ModelFile, target: Path) -> None:
    name = spec.name
    target.parent.mkdir(parents=True, exist_ok=True)
    part = target.with_name(target.name + ".part")
    url = HF.format(repo=spec.repo, path=spec.path)
    have = part.stat().st_size if part.exists() else 0
    request = urllib.request.Request(url, headers={"Range": f"bytes={have}-"} if have else {})
    try:
        with urllib.request.urlopen(request, timeout=60) as r:
            resumed = r.status == 206
            expected = int(r.headers.get("Content-Length") or 0) + (have if resumed else 0)
            with part.open("ab" if resumed else "wb") as out:
                shutil.copyfileobj(r, out, 1 << 18)
    except urllib.error.HTTPError as e:
        if e.code == 416:  # the partial file does not fit the remote one: start over next time
            part.unlink()
        raise
    size = part.stat().st_size
    if expected and size > expected:
        part.unlink()
    if expected and size != expected:
        raise OSError(f"{name}: download stopped early ({size} of {expected} bytes), try again")
    with part.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != spec.sha256:
            part.unlink()
            raise OSError(f"{name}: checksum does not match")
    os.replace(part, target)
