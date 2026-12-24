"""SQLite storage. One short-lived connection per task; WAL lets search read while indexing."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from app.config import get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS photos (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL UNIQUE,          -- relative to the photos folder
    hash TEXT NOT NULL,
    size INTEGER NOT NULL,
    mtime_ns INTEGER NOT NULL,
    width INTEGER,
    height INTEGER,
    taken_at TEXT,
    missing INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS photos_hash ON photos(hash);
CREATE TABLE IF NOT EXISTS stages (
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    stage TEXT NOT NULL,
    version INTEGER NOT NULL,
    error TEXT,                         -- NULL when the stage succeeded
    PRIMARY KEY (photo_id, stage)
);
CREATE TABLE IF NOT EXISTS embeddings (
    photo_id INTEGER PRIMARY KEY REFERENCES photos(id) ON DELETE CASCADE,
    vector BLOB NOT NULL,
    changed INTEGER NOT NULL DEFAULT (unixepoch('subsec') * 1000)
);
CREATE VIRTUAL TABLE IF NOT EXISTS ocr USING fts5(  -- rowid is the picture
    text, tokenize = "porter unicode61 remove_diacritics 2"
);
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    kind TEXT NOT NULL CHECK (kind IN ('person', 'cat', 'dog')),
    color INTEGER                       -- which gel, 0 to 7; kept for as long as the name exists
);
CREATE TABLE IF NOT EXISTS aliases (    -- other words for a subject, such as "me"
    alias TEXT PRIMARY KEY COLLATE NOCASE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS sightings (  -- one face or one animal in one picture
    id INTEGER PRIMARY KEY,
    photo_id INTEGER NOT NULL REFERENCES photos(id) ON DELETE CASCADE,
    kind TEXT NOT NULL CHECK (kind IN ('person', 'cat', 'dog')),
    x REAL NOT NULL, y REAL NOT NULL, w REAL NOT NULL, h REAL NOT NULL,
    score REAL NOT NULL,
    vector BLOB NOT NULL,
    subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL,
    confirmed INTEGER NOT NULL DEFAULT 0, -- 1: said by the user, 0: worked out by the app
    similarity REAL,
    dismissed INTEGER NOT NULL DEFAULT 0 -- 1: the user says there is nobody here
);
CREATE INDEX IF NOT EXISTS sightings_photo ON sightings(photo_id);
CREATE INDEX IF NOT EXISTS sightings_subject ON sightings(subject_id);
CREATE TABLE IF NOT EXISTS rejections ( -- "this is not them"
    sighting_id INTEGER NOT NULL REFERENCES sightings(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    PRIMARY KEY (sighting_id, subject_id)
);
CREATE TABLE IF NOT EXISTS examples (   -- vectors from pictures given as examples, not the pictures
    id INTEGER PRIMARY KEY,
    subject_id INTEGER NOT NULL REFERENCES subjects(id) ON DELETE CASCADE,
    vector BLOB NOT NULL
);
"""


def init_db() -> None:
    get_settings().data_dir.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        db.execute("PRAGMA journal_mode=WAL")
        db.executescript(SCHEMA)
        if "dismissed" not in {r["name"] for r in db.execute("PRAGMA table_info(sightings)")}:
            db.execute("ALTER TABLE sightings ADD COLUMN dismissed INTEGER NOT NULL DEFAULT 0")
        # Libraries made before names had a stored color
        if "color" not in {r["name"] for r in db.execute("PRAGMA table_info(subjects)")}:
            db.execute("ALTER TABLE subjects ADD COLUMN color INTEGER")
            db.execute(
                "UPDATE subjects SET color = "
                "(SELECT count(*) FROM subjects s WHERE s.id < subjects.id) % 8"
            )


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Commits on success, rolls back on error, always closes."""
    db = sqlite3.connect(get_settings().data_dir / "app.db", timeout=30)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA secure_delete=ON")  # deleted faces and words are overwritten
    try:
        with db:
            yield db
    finally:
        db.close()
