import io
import sqlite3
from typing import Annotated, Literal

import numpy as np
from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field, StringConstraints

from app.api.uploads import read_picture
from app.db import connect
from app.indexing.pets import crop
from app.indexing.thumbs import copy_path, open_copy
from app.people import assign, groups

router = APIRouter(prefix="/api", tags=["people and pets"])
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


COLORS = 8


def free_color(db: sqlite3.Connection) -> int:
    """The color fewest names have, so two people only share one when all are taken."""
    used = [r["color"] for r in db.execute("SELECT color FROM subjects")]
    return min(range(COLORS), key=used.count)


class NewSubject(BaseModel):
    name: Name
    kind: Literal["person", "cat", "dog"] = "person"
    aliases: list[Name] = Field(default=[], max_length=10)
    sightings: list[int] = Field(default=[], max_length=5000)


class SubjectChange(BaseModel):
    name: Name | None = None
    aliases: list[Name] | None = Field(default=None, max_length=10)


class Sightings(BaseModel):
    sightings: list[int] = Field(min_length=1, max_length=5000)


class Assignment(BaseModel):
    subject_id: int | None  # null: "this is not them"


def _subject(db: sqlite3.Connection, subject_id: int) -> sqlite3.Row:
    row = db.execute("SELECT * FROM subjects WHERE id=?", (subject_id,)).fetchone()
    if row is None:
        raise HTTPException(404, "Person or pet not found")
    return row


def _set_words(db: sqlite3.Connection, subject_id: int, name: str, aliases: list[str]) -> None:
    """A word may only mean one person or pet, or searching for it would be a guess."""
    words = {a.lower(): a for a in aliases if a.lower() != name.lower()}
    for word in (name.lower(), *words):
        clash = db.execute(
            "SELECT name FROM subjects WHERE name=? AND id!=? UNION "
            "SELECT s.name FROM aliases a JOIN subjects s ON s.id=a.subject_id "
            "WHERE a.alias=? AND a.subject_id!=?",
            (word, subject_id, word, subject_id),
        ).fetchone()
        if clash:
            raise HTTPException(409, f"“{word}” already means {clash['name']}")
    db.execute("DELETE FROM aliases WHERE subject_id=?", (subject_id,))
    db.executemany(
        "INSERT INTO aliases (alias, subject_id) VALUES (?, ?)",
        [(a, subject_id) for a in words.values()],
    )


def _confirm(db: sqlite3.Connection, subject: sqlite3.Row, sightings: list[int]) -> None:
    for sighting in sightings:
        done = db.execute(
            "UPDATE sightings SET subject_id=?, confirmed=1, similarity=NULL "
            "WHERE id=? AND kind=? AND dismissed=0",
            (subject["id"], sighting, subject["kind"]),
        )
        if not done.rowcount:
            raise HTTPException(422, "That face or animal does not exist or is of another kind")
        db.execute(
            "DELETE FROM rejections WHERE sighting_id=? AND subject_id=?",
            (sighting, subject["id"]),
        )


@router.get("/subjects")
def subjects() -> list[dict]:
    with connect() as db:
        aliases: dict[int, list[str]] = {}
        for r in db.execute("SELECT * FROM aliases ORDER BY alias"):
            aliases.setdefault(r["subject_id"], []).append(r["alias"])
        rows = db.execute(
            """SELECT s.*, count(DISTINCT p.id) AS photos,
                 (SELECT c.id FROM sightings c JOIN photos q ON q.id=c.photo_id
                  WHERE c.subject_id=s.id AND q.missing=0
                  ORDER BY c.confirmed DESC, c.w * c.h * c.score DESC LIMIT 1) AS cover
               FROM subjects s LEFT JOIN sightings g ON g.subject_id=s.id
               LEFT JOIN photos p ON p.id=g.photo_id AND p.missing=0
               GROUP BY s.id ORDER BY s.name COLLATE NOCASE"""
        ).fetchall()
    return [{**dict(r), "aliases": aliases.get(r["id"], [])} for r in rows]


@router.post("/subjects", status_code=201)
def create(new: NewSubject) -> dict:
    with connect() as db:
        if db.execute("SELECT 1 FROM subjects WHERE name=?", (new.name,)).fetchone():
            raise HTTPException(409, f"“{new.name}” already exists")
        subject_id = db.execute(
            "INSERT INTO subjects (name, kind, color) VALUES (?, ?, ?)",
            (new.name, new.kind, free_color(db)),
        ).lastrowid
        _set_words(db, subject_id, new.name, new.aliases)
        _confirm(db, _subject(db, subject_id), new.sightings)
    assign()
    return {"id": subject_id}


@router.patch("/subjects/{subject_id}")
def change(subject_id: int, new: SubjectChange) -> dict:
    with connect() as db:
        old = _subject(db, subject_id)
        kept = [
            r["alias"]
            for r in db.execute("SELECT alias FROM aliases WHERE subject_id=?", (subject_id,))
        ]
        name = new.name or old["name"]
        _set_words(db, subject_id, name, kept if new.aliases is None else new.aliases)
        db.execute("UPDATE subjects SET name=? WHERE id=?", (name, subject_id))
    return {"id": subject_id}


@router.delete("/subjects/{subject_id}", status_code=204)
def delete(subject_id: int) -> None:
    """Forgets the name, its examples and its matches. The pictures stay."""
    with connect() as db:
        _subject(db, subject_id)
        db.execute(
            "UPDATE sightings SET confirmed=0, similarity=NULL WHERE subject_id=?", (subject_id,)
        )
        db.execute("DELETE FROM subjects WHERE id=?", (subject_id,))
    assign()


@router.post("/subjects/{subject_id}/merge/{other_id}")
def merge(subject_id: int, other_id: int) -> dict:
    """Moves everything known about `other_id` into `subject_id`."""
    with connect() as db:
        a, b = _subject(db, subject_id), _subject(db, other_id)
        if a["id"] == b["id"] or a["kind"] != b["kind"]:
            raise HTTPException(422, "Only two different people, or two pets of a kind, can merge")
        for table in ("sightings", "examples", "aliases"):
            db.execute(f"UPDATE {table} SET subject_id=? WHERE subject_id=?", (a["id"], b["id"]))
        db.execute(
            "INSERT OR IGNORE INTO rejections SELECT sighting_id, ? FROM rejections "
            "WHERE subject_id=?",
            (a["id"], b["id"]),
        )
        db.execute("DELETE FROM subjects WHERE id=?", (b["id"],))
        db.execute(
            "DELETE FROM rejections WHERE subject_id=? AND sighting_id IN "
            "(SELECT id FROM sightings WHERE subject_id=? AND confirmed=1)",
            (a["id"], a["id"]),
        )
        db.execute("INSERT OR IGNORE INTO aliases VALUES (?, ?)", (b["name"], a["id"]))
    assign()
    return {"id": subject_id}


@router.post("/subjects/{subject_id}/examples", status_code=201)
def add_example(subject_id: int, request: Request, file: Annotated[UploadFile, File()]) -> dict:
    """Learns from a picture. Only its numeric description is kept, not the picture."""
    with connect() as db:
        kind = _subject(db, subject_id)["kind"]
    vector = request.app.state.search.models.example(read_picture(file), kind)
    if vector is None:
        what = "face" if kind == "person" else kind
        raise HTTPException(422, f"No {what} was found in that picture. Try a clearer one")
    with connect() as db:
        db.execute(
            "INSERT INTO examples (subject_id, vector) VALUES (?, ?)",
            (subject_id, vector.astype(np.float32).tobytes()),
        )
    assign()
    with connect() as db:
        photos = db.execute(
            "SELECT count(DISTINCT photo_id) FROM sightings WHERE subject_id=?", (subject_id,)
        ).fetchone()[0]
    return {"photos": photos}


@router.post("/subjects/{subject_id}/sightings")
def confirm(subject_id: int, chosen: Sightings) -> dict:
    """The user says all of these are this person or pet."""
    with connect() as db:
        _confirm(db, _subject(db, subject_id), chosen.sightings)
    assign()
    return {"id": subject_id}


@router.get("/groups")
def unnamed_groups() -> list[dict]:
    return groups()


@router.post("/sightings/{sighting_id}/assign")
def set_sighting(sighting_id: int, choice: Assignment) -> dict:
    with connect() as db:
        row = db.execute("SELECT * FROM sightings WHERE id=?", (sighting_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Face or animal not found")
        if choice.subject_id is None:
            if row["subject_id"] is not None:
                db.execute(
                    "INSERT OR IGNORE INTO rejections VALUES (?, ?)",
                    (sighting_id, row["subject_id"]),
                )
            db.execute(
                "UPDATE sightings SET subject_id=NULL, confirmed=0, similarity=NULL WHERE id=?",
                (sighting_id,),
            )
        else:
            _confirm(db, _subject(db, choice.subject_id), [sighting_id])
    assign()
    return {"id": sighting_id}


@router.delete("/sightings/{sighting_id}", status_code=204)
def dismiss(sighting_id: int) -> None:
    """The user says there is no face or animal here at all."""
    with connect() as db:
        # The row stays, marked, so the same mistake does not return when pictures are read again.
        done = db.execute(
            "UPDATE sightings SET dismissed=1, subject_id=NULL, confirmed=0, similarity=NULL "
            "WHERE id=? AND dismissed=0",
            (sighting_id,),
        )
        if not done.rowcount:
            raise HTTPException(404, "Face or animal not found")
    assign()


@router.get("/sightings/{sighting_id}/image")
def sighting_image(sighting_id: int) -> Response:
    with connect() as db:
        row = db.execute(
            "SELECT s.* FROM sightings s JOIN photos p ON p.id=s.photo_id "
            "WHERE s.id=? AND p.missing=0",
            (sighting_id,),
        ).fetchone()
    if row is None or not copy_path(row["photo_id"], "large").exists():
        raise HTTPException(404, "Face or animal not found")
    image = crop(open_copy(row["photo_id"]), (row["x"], row["y"], row["w"], row["h"]), 0.35)
    image.thumbnail((240, 240))
    out = io.BytesIO()
    image.save(out, "WEBP", quality=82)
    return Response(out.getvalue(), media_type="image/webp", headers={"Cache-Control": "no-cache"})
