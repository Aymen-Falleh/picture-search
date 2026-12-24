"""All picture vectors in memory. 2,000 pictures take about 6 MB, so exact search is instant."""

import threading
from dataclasses import dataclass

import numpy as np

from app.db import connect


@dataclass(frozen=True)
class Vectors:
    ids: np.ndarray
    matrix: np.ndarray


class Library:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._key: tuple | None = None
        self._vectors = Vectors(np.empty(0, np.int64), np.empty((0, 768), np.float32))

    def vectors(self) -> Vectors:
        """Reloaded only when pictures were added, changed, hidden or restored."""
        with self._lock, connect() as db:
            key = tuple(
                db.execute(
                    "SELECT count(*), coalesce(sum(p.id), 0), coalesce(max(e.changed), 0) "
                    "FROM embeddings e JOIN photos p ON p.id = e.photo_id WHERE p.missing = 0"
                ).fetchone()
            )
            if key != self._key:
                rows = db.execute(
                    "SELECT p.id, e.vector FROM embeddings e JOIN photos p ON p.id = e.photo_id "
                    "WHERE p.missing = 0 ORDER BY p.id"
                ).fetchall()
                if rows:
                    matrix = np.stack([np.frombuffer(r["vector"], np.float32) for r in rows])
                    self._vectors = Vectors(np.array([r["id"] for r in rows]), matrix)
                else:
                    self._vectors = Vectors(np.empty(0, np.int64), np.empty((0, 768), np.float32))
                self._key = key
            return self._vectors
