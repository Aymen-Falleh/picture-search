"""Finds new, changed, moved and removed pictures without ever writing to the photos folder."""

import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings
from app.db import connect

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


@dataclass
class ScanResult:
    added: int = 0
    changed: int = 0
    moved: int = 0
    missing: int = 0
    unreadable: int = 0


def file_hash(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def find_files(root: Path) -> dict[str, os.stat_result]:
    """Real files only: links could point outside the photos folder."""
    found = {}
    for folder, dirs, names in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in names:
            path = Path(folder, name)
            if name.startswith(".") or path.suffix.lower() not in EXTENSIONS or path.is_symlink():
                continue
            try:
                found[path.relative_to(root).as_posix()] = path.stat()
            except OSError:
                continue
    return found


def scan() -> ScanResult:
    root, result = get_settings().photos_dir, ScanResult()
    if not root.is_dir():
        raise FileNotFoundError(f"Photos folder not found: {root}")
    files = find_files(root)
    with connect() as db:
        known = {r["path"]: r for r in db.execute("SELECT * FROM photos")}
    gone = {p: r for p, r in known.items() if p not in files}
    gone_by_hash = {r["hash"]: r for r in gone.values()}

    for path, stat in files.items():
        old = known.get(path)
        same = old and (old["size"], old["mtime_ns"]) == (stat.st_size, stat.st_mtime_ns)
        if same and not old["missing"]:
            continue
        try:
            digest = file_hash(root / path)
        except OSError:
            result.unreadable += 1
            continue
        values = (path, digest, stat.st_size, stat.st_mtime_ns)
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
