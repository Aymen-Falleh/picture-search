import os

import pytest

from app.db import connect
from app.indexing.pipeline import Indexer, Stage
from app.indexing.scan import scan


def rows(sql):
    with connect() as db:
        return [tuple(r) for r in db.execute(sql)]


def recorder(log, fail=(), on_photo=lambda photo: None):
    def load():
        def work(photo):
            on_photo(photo)
            if photo["path"] in fail:
                raise ValueError("broken file")
            log.append(photo["path"])
            return lambda db: db.execute(
                "INSERT OR REPLACE INTO embeddings (photo_id, vector) VALUES (?, ?)",
                (photo["id"], b"v"),
            )

        return work

    return Stage("embed", 1, load)


def test_scan_finds_pictures_and_ignores_the_rest(library, tmp_path):
    (library / "trip").mkdir()
    (library / "trip" / "a.JPG").write_bytes(b"a")
    (library / "notes.txt").write_bytes(b"x")
    (library / ".hidden.jpg").write_bytes(b"h")
    (tmp_path / "secret.jpg").write_bytes(b"s")
    os.symlink(tmp_path / "secret.jpg", library / "link.jpg")
    assert scan().added == 1
    assert rows("SELECT path FROM photos") == [("trip/a.JPG",)]
    assert scan().added == 0


def test_moved_picture_keeps_its_identity_and_work(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    log = []
    Indexer([recorder(log)]).run()
    before = rows("SELECT id FROM photos")
    (library / "a.jpg").rename(library / "b.jpg")
    assert scan().moved == 1
    Indexer([recorder(log)]).run()
    assert rows("SELECT id FROM photos") == before
    assert log == ["a.jpg"]


def test_changed_picture_is_indexed_again(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    log = []
    Indexer([recorder(log)]).run()
    (library / "a.jpg").write_bytes(b"different")
    assert scan().changed == 1
    Indexer([recorder(log)]).run()
    assert log == ["a.jpg", "a.jpg"]


def test_removed_picture_is_hidden_then_restored(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    (library / "a.jpg").unlink()
    assert scan().missing == 1
    (library / "a.jpg").write_bytes(b"a")
    assert scan().added == 0
    assert rows("SELECT missing FROM photos") == [(0,)]


def test_broken_picture_does_not_stop_the_others(library):
    for name in "abc":
        (library / f"{name}.jpg").write_bytes(name.encode())
    scan()
    log = []
    indexer = Indexer([recorder(log, fail={"b.jpg"})])
    indexer.run()
    assert sorted(log) == ["a.jpg", "c.jpg"]
    assert (indexer.progress.state, indexer.progress.failed) == ("idle", 1)
    assert rows("SELECT count(*) FROM stages WHERE error IS NOT NULL") == [(1,)]


def test_stopping_midway_resumes_without_duplicates(library):
    for i in range(6):
        (library / f"{i}.jpg").write_bytes(str(i).encode())
    scan()
    log = []

    def crash(photo):
        if len(log) == 3:
            raise KeyboardInterrupt  # not an Exception: ends the run like a kill would

    with pytest.raises(KeyboardInterrupt):
        Indexer([recorder(log, on_photo=crash)]).run()
    assert rows("SELECT count(*) FROM stages") == [(3,)]
    Indexer([recorder(log)]).run()
    assert sorted(log) == [f"{i}.jpg" for i in range(6)]
    assert rows("SELECT count(*) FROM embeddings") == [(6,)]
