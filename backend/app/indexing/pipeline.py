"""Runs each stage over the pictures that still need it.

A picture's result and its "done" mark are saved in one transaction, so stopping at any
moment loses at most the picture in progress. One model is in memory at a time.
"""

import gc
import sqlite3
import threading
from collections.abc import Callable
from dataclasses import dataclass, field

from app.db import connect

STOPPED = "The app stopped while reading this picture"
STOPPED_AGAIN = "The app stopped twice while reading this picture, so it is left out"

Work = Callable[[sqlite3.Row], Callable[[sqlite3.Connection], None]]


@dataclass(frozen=True)
class Stage:
    name: str
    version: int  # raise it to redo this stage for every picture
    load: Callable[[], Work]  # loads the model; work(photo) returns a function that saves


@dataclass
class Progress:
    state: str = "idle"  # idle | running | paused | failed
    stage: str = ""
    done: int = 0
    total: int = 0
    failed: int = 0
    error: str = ""
    unreadable: list[str] = field(default_factory=list)  # files the folder scan could not use


@dataclass
class Indexer:
    stages: list[Stage]
    before: Callable[[], object] | None = None
    after: Callable[[], object] | None = None
    progress: Progress = field(default_factory=Progress)
    _stop: threading.Event = field(default_factory=threading.Event)
    _thread: threading.Thread | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def start(self) -> bool:
        """False when it is already running."""
        with self._lock:
            if self._thread and self._thread.is_alive():
                return False
            self._stop.clear()
            self.progress = Progress(state="running")
            self._thread = threading.Thread(target=self._guarded, name="indexer", daemon=True)
            self._thread.start()
            return True

    def pause(self, timeout: float | None = None) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout)

    def _guarded(self) -> None:
        try:
            self.run()
        except Exception as e:  # noqa: BLE001 - shown to the user instead of dying silently
            self.progress.state, self.progress.error = "failed", f"{type(e).__name__}: {e}"

    def run(self) -> None:
        self.progress.state = "running"
        with connect() as db:  # the cause of a failure may be gone, so each start tries again
            db.execute(
                "DELETE FROM stages WHERE error IS NOT NULL AND error NOT IN (?, ?)",
                (STOPPED, STOPPED_AGAIN),
            )
        if self.before:
            found = self.before()
            self.progress.unreadable = list(getattr(found, "unreadable", []))
        for stage in self.stages:
            if self._stop.is_set():
                break
            self._run_stage(stage)
        if self.after:
            self.after()
        self.progress.state = "paused" if self._stop.is_set() else "idle"

    def _mark(self, photo, stage: Stage, error: str | None, save=None) -> None:
        with connect() as db:
            if save:
                save(db)
            db.execute(
                "INSERT OR REPLACE INTO stages (photo_id, stage, version, error) "
                "VALUES (?, ?, ?, ?)",
                (photo["id"], stage.name, stage.version, error),
            )

    def _run_stage(self, stage: Stage) -> None:
        with connect() as db:
            todo = db.execute(
                """SELECT p.*, s.error AS stopped FROM photos p
                   LEFT JOIN stages s ON s.photo_id = p.id AND s.stage = :stage
                     AND s.version = :version
                   LEFT JOIN stages f ON f.photo_id = p.id AND f.stage = :first
                     AND f.stage != :stage
                   WHERE p.missing = 0 AND f.error IS NULL
                     AND (s.photo_id IS NULL OR s.error = :stopped)
                   ORDER BY s.error IS NOT NULL, p.id""",
                {
                    "stage": stage.name,
                    "version": stage.version,
                    "first": self.stages[0].name,  # the others work on what it makes
                    "stopped": STOPPED,
                },
            ).fetchall()
        p = self.progress
        p.stage, p.done, p.total = stage.name, 0, len(todo)
        if not todo:
            return
        work = stage.load()
        for photo in todo:
            if self._stop.is_set():
                break
            # Marked before the work: if this picture brings the app down, it goes last next
            # time, and after a second time it is left alone.
            self._mark(photo, stage, STOPPED_AGAIN if photo["stopped"] else STOPPED)
            save, error = None, None
            try:
                save = work(photo)
            except Exception as e:  # noqa: BLE001 - one bad file must not stop the rest
                error = f"{type(e).__name__}: {e}"[:300]
                p.failed += 1
            self._mark(photo, stage, error, save)
            p.done += 1
        del work
        gc.collect()
