"""Finds new, changed, moved and removed pictures without ever writing to the photos folder."""

import hashlib
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from app.config import get_settings
from app.db import connect
from app.indexing.thumbs import delete_copies

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


@dataclass
class ScanResult:
    added: int = 0
    changed: int = 0
    moved: int = 0
    missing: int = 0
    unreadable: list[str] = field(default_factory=list)


def file_hash(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def find_files(root: Path) -> tuple[dict[str, os.stat_result], list[str]]:
    """Real files only: links could point outside the photos folder. Also names it cannot use."""
    found, odd = {}, []
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in names:
            path = Path(folder, name)
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS:
                continue
            try:
                info = path.lstat()
            except OSError:
                continue
            if not stat.S_ISREG(info.st_mode):
                continue
            key = path.relative_to(root).as_posix()
            try:
                key.encode("utf-8")
            except UnicodeEncodeError:  # such names come from old archives
                odd.append(key.encode("utf-8", "replace").decode())
                continue
            found[key] = info
    return found, odd


def scan() -> ScanResult:
    root, result = get_settings().photos_dir, ScanResult()
    if not root.is_dir():
        raise FileNotFoundError(f"Photos folder not found: {root}")
    files, result.unreadable = find_files(root)
    with connect() as db:
        known = {r["path"]: r for r in db.execute("SELECT * FROM photos")}
    gone = {p: r for p, r in known.items() if p not in files}
    gone_by_hash = {r["hash"]: r for r in gone.values()}

    for path, info in files.items():
        old = known.get(path)
        same = old and (old["size"], old["mtime_ns"]) == (info.st_size, info.st_mtime_ns)
        if same and not old["missing"]:
            continue
        try:
            digest = file_hash(root / path)
        except OSError:
            result.unreadable.append(path)
            continue
        values = (path, digest, info.st_size, info.st_mtime_ns)
        update = "UPDATE photos SET path=?, hash=?, size=?, mtime_ns=?, missing=0 WHERE id=?"
        with connect() as db:
            if old:
                db.execute(update, (*values, old["id"]))
                if old["hash"] != digest:
                    db.execute("DELETE FROM stages WHERE photo_id=?", (old["id"],))
                    result.changed += 1
            elif digest in gone_by_hash:
                moved = gone_by_hash.pop(digest)
                gone.pop(moved["path"])
                db.execute(update, (*values, moved["id"]))
                result.moved += 1
            else:
                db.execute(
                    "INSERT INTO photos (path, hash, size, mtime_ns) VALUES (?, ?, ?, ?)", values
                )
                result.added += 1

    # Kept rather than deleted, so an unplugged drive does not lose names and corrections.
    with connect() as db:
        for row in gone.values():
            if not row["missing"]:
                db.execute("UPDATE photos SET missing=1 WHERE id=?", (row["id"],))
                result.missing += 1
    return result


def forget_missing() -> int:
    """Deletes everything kept about pictures that are no longer in the folder."""
    with connect() as db:
        gone = [r["id"] for r in db.execute("SELECT id FROM photos WHERE missing=1")]
        for photo in gone:
            db.execute("DELETE FROM ocr WHERE rowid=?", (photo,))
            db.execute("DELETE FROM photos WHERE id=?", (photo,))
    for photo in gone:
        delete_copies(photo)
    return len(gone)
