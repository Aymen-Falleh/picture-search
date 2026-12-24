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
        if self.before:
            self.before()
        for stage in self.stages:
            if self._stop.is_set():
                break
            self._run_stage(stage)
        if self.after:
            self.after()
        self.progress.state = "paused" if self._stop.is_set() else "idle"

    def _run_stage(self, stage: Stage) -> None:
        with connect() as db:
            todo = db.execute(
                """SELECT p.* FROM photos p
                   LEFT JOIN stages s ON s.photo_id = p.id AND s.stage = ? AND s.version = ?
                   WHERE p.missing = 0 AND s.photo_id IS NULL ORDER BY p.id""",
                (stage.name, stage.version),
            ).fetchall()
        p = self.progress
        p.stage, p.done, p.total = stage.name, 0, len(todo)
        if not todo:
            return
        work = stage.load()
        for photo in todo:
            if self._stop.is_set():
                break
            save, error = None, None
            try:
                save = work(photo)
            except Exception as e:  # noqa: BLE001 - one bad file must not stop the rest
                error = f"{type(e).__name__}: {e}"[:300]
                p.failed += 1
            with connect() as db:
                if save:
                    save(db)
                db.execute(
                    "INSERT OR REPLACE INTO stages (photo_id, stage, version, error) "
                    "VALUES (?, ?, ?, ?)",
                    (photo["id"], stage.name, stage.version, error),
                )
            p.done += 1
        del work
        gc.collect()
