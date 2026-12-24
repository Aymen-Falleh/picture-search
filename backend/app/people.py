"""Decides who is who, from what the user confirmed. Works the same for people and pets."""

import sqlite3
from dataclasses import dataclass

import numpy as np

from app.db import connect


@dataclass(frozen=True)
class Limits:
    match: float  # similarity needed to recognize someone
    sure: float  # similarity needed to serve as an extra reference
    group: float  # similarity needed to be suggested as the same person


LIMITS = {
    "person": Limits(0.42, 0.60, 0.45),
    "cat": Limits(0.88, 0.92, 0.90),
    "dog": Limits(0.88, 0.92, 0.90),
}


def matrix(rows: list[sqlite3.Row]) -> np.ndarray:
    return np.stack([np.frombuffer(r["vector"], np.float32) for r in rows])


def _overlap(a: tuple, b: tuple) -> float:
    """Shared area of two boxes (x, y, width, height), from 0 to 1."""
    across = min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])
    down = min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])
    if across <= 0 or down <= 0:
        return 0.0
    shared = across * down
    return shared / (a[2] * a[3] + b[2] * b[3] - shared)


def same_sighting(old: list[sqlite3.Row], kind: str, box: tuple, vector: np.ndarray):
    """The earlier row for this face or animal: the same place and alike, or surely the same."""
    alike, sure = (0.3 if kind == "person" else 0.7), LIMITS[kind].sure
    best, most = None, 0.0
    for row in old:
        likeness = float(np.frombuffer(row["vector"], np.float32) @ vector)
        place = _overlap(box, (row["x"], row["y"], row["w"], row["h"]))
        same = (place >= 0.5 and likeness >= alike) or likeness >= sure
        if same and place + likeness > most:
            best, most = row, place + likeness
    return best


def assign() -> None:
    """Recomputes every automatic name. Confirmed and rejected ones always win."""
    with connect() as db:
        for kind in LIMITS:
            _assign_kind(db, kind)


def _assign_kind(db: sqlite3.Connection, kind: str) -> None:
    db.execute(
        "UPDATE sightings SET subject_id=NULL, similarity=NULL WHERE kind=? AND confirmed=0",
        (kind,),
    )
    rows = db.execute(
        "SELECT * FROM sightings WHERE kind=? AND dismissed=0 ORDER BY id", (kind,)
    ).fetchall()
    subjects = [r["id"] for r in db.execute("SELECT id FROM subjects WHERE kind=?", (kind,))]
    if not rows or not subjects:
        return
    limits, vectors = LIMITS[kind], matrix(rows)
    at = {r["id"]: i for i, r in enumerate(rows)}
    refused = np.zeros((len(rows), len(subjects)), bool)
    for r in db.execute("SELECT * FROM rejections"):
        if r["sighting_id"] in at and r["subject_id"] in subjects:
            refused[at[r["sighting_id"]], subjects.index(r["subject_id"])] = True

    def scores(references: list[np.ndarray]) -> np.ndarray:
        out = np.full((len(rows), len(subjects)), -1.0, np.float32)
        for s, refs in enumerate(references):
            if len(refs):
                out[:, s] = (vectors @ refs.T).max(axis=1)
        out[refused] = -1
        return out

    known = []
    for subject in subjects:
        given = db.execute("SELECT vector FROM examples WHERE subject_id=?", (subject,)).fetchall()
        confirmed = [r for r in rows if r["confirmed"] and r["subject_id"] == subject]
        known.append(matrix([*given, *confirmed]) if given or confirmed else np.empty((0, 1)))

    first = scores(known)
    winner = first.argmax(axis=1)
    sure = first.max(axis=1) >= limits.sure
    more = [
        np.concatenate([refs, vectors[sure & (winner == s)]]) if len(refs) else refs
        for s, refs in enumerate(known)
    ]
    final = scores(more)

    # Nobody appears twice in one picture, so only the best face can carry a name.
    taken = {(r["photo_id"], r["subject_id"]) for r in rows if r["confirmed"]}
    order = np.argsort(-final.max(axis=1), kind="stable")
    for i in order:
        s = int(final[i].argmax())
        value, row = float(final[i, s]), rows[i]
        if value < limits.match:
            break
        slot = (row["photo_id"], subjects[s])
        if row["confirmed"] or slot in taken:
            continue
        taken.add(slot)
        db.execute(
            "UPDATE sightings SET subject_id=?, similarity=? WHERE id=?",
            (subjects[s], round(min(value, 1.0), 3), row["id"]),
        )


def groups(smallest: int = 2) -> list[dict]:
    """Unnamed faces and animals that look alike, largest group first."""
    found = []
    with connect() as db:
        for kind, limits in LIMITS.items():
            rows = db.execute(
                "SELECT s.* FROM sightings s JOIN photos p ON p.id = s.photo_id "
                "WHERE s.kind=? AND s.subject_id IS NULL AND s.confirmed=0 AND s.dismissed=0 AND p.missing=0 "
                "ORDER BY s.w * s.h * s.score DESC",
                (kind,),
            ).fetchall()
            if not rows:
                continue
            sums: list[np.ndarray] = []
            members: list[list[sqlite3.Row]] = []
            for row, v in zip(rows, matrix(rows), strict=True):
                if sums:
                    centres = np.stack(sums)
                    near = centres @ v / np.linalg.norm(centres, axis=1)
                    best = int(near.argmax())
                    if near[best] >= limits.group:
                        sums[best] = sums[best] + v
                        members[best].append(row)
                        continue
                sums.append(v.copy())
                members.append([row])
            for group in members:
                photos = {r["photo_id"] for r in group}
                if len(photos) >= smallest:
                    ids = [r["id"] for r in group]
                    found.append({"kind": kind, "sightings": ids, "photos": len(photos)})
    return sorted(found, key=lambda g: -g["photos"])
