import io
import os
import threading

import numpy as np
import pytest
from PIL import Image

from app import model_files
from app.db import connect
from app.indexing import thumbs
from app.indexing.pipeline import Indexer, Stage
from app.indexing.scan import find_files, forget_missing, scan
from app.indexing.stages import save_sightings
from app.indexing.thumbs import copy_path, make_copies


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
    assert rows("SELECT count(*) FROM stages WHERE error IS NULL") == [(3,)]
    Indexer([recorder(log)]).run()
    assert sorted(log) == [f"{i}.jpg" for i in range(6)]
    assert rows("SELECT count(*) FROM embeddings") == [(6,)]


def test_a_failure_is_tried_again_at_the_next_start(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    Indexer([recorder([], fail={"a.jpg"})]).run()
    log = []
    Indexer([recorder(log)]).run()
    assert log == ["a.jpg"]


def test_a_picture_that_brings_the_app_down_goes_last_then_is_left_out(library):
    for name in "abc":
        (library / f"{name}.jpg").write_bytes(name.encode())
    scan()

    def crash(photo):
        if photo["path"] == "a.jpg":
            raise KeyboardInterrupt

    log = []
    for _ in range(2):
        with pytest.raises(KeyboardInterrupt):
            Indexer([recorder(log, on_photo=crash)]).run()
    assert sorted(log) == ["b.jpg", "c.jpg"]
    Indexer([recorder(log, on_photo=crash)]).run()  # third time: not attempted
    assert rows("SELECT error FROM stages WHERE error IS NOT NULL")[0][0].startswith(
        "The app stopped"
    )


def test_later_steps_skip_a_picture_without_copies(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    first, log = recorder([], fail={"a.jpg"}), []
    Indexer([first, Stage("faces", 1, recorder(log).load)]).run()
    assert log == [] and rows("SELECT count(*) FROM stages") == [(1,)]


def test_odd_files_do_not_stop_the_scan(library):
    (library / "ok.jpg").write_bytes(b"a")
    os.mkfifo(library / "pipe.jpg")
    with open(os.fsencode(library) + b"/caf\xe9.jpg", "wb") as f:
        f.write(b"b")
    files, odd = find_files(library)
    assert list(files) == ["ok.jpg"] and len(odd) == 1
    assert scan().added == 1


def test_forgetting_missing_pictures_leaves_nothing(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    with connect() as db:
        db.execute("INSERT INTO ocr (rowid, text) VALUES (1, 'secret')")
    copy_path(1, "large").parent.mkdir(parents=True)
    copy_path(1, "large").write_bytes(b"copy")
    (library / "a.jpg").unlink()
    scan()
    assert forget_missing() == 1
    assert not copy_path(1, "large").exists()
    assert rows("SELECT (SELECT count(*) FROM photos) + (SELECT count(*) FROM ocr)") == [(0,)]


def unit(*values):
    v = np.zeros(128, np.float32)
    v[: len(values)] = values
    return v / np.linalg.norm(v)


def test_reading_faces_again_keeps_what_the_user_said(library):
    (library / "a.jpg").write_bytes(b"a")
    scan()
    left, right, third = (0.1, 0.1, 0.2, 0.2), (0.6, 0.1, 0.2, 0.2), (0.1, 0.6, 0.1, 0.1)
    ann, bob, cloth = unit(1), unit(0, 1), unit(0, 0, 1)
    with connect() as db:
        found = [("person", b, 0.9, v) for b, v in ((left, ann), (right, bob), (third, cloth))]
        save_sightings(1, ("person",), found)(db)
        db.execute("INSERT INTO subjects (id, name, kind) VALUES (1, 'Ann', 'person')")
        db.execute("UPDATE sightings SET subject_id=1, confirmed=1 WHERE id=1")
        db.execute("INSERT INTO rejections VALUES (2, 1)")
        db.execute("UPDATE sightings SET dismissed=1 WHERE id=3")
        moved = (0.62, 0.11, 0.2, 0.2)
        again = [("person", moved, 0.8, unit(0.1, 1)), ("person", third, 0.9, cloth)]
        save_sightings(1, ("person",), [*again, ("person", left, 0.7, unit(1, 0.1))])(db)
    assert rows("SELECT id, confirmed, dismissed, round(score, 1) FROM sightings ORDER BY id") == [
        (1, 1, 0, 0.7), (2, 0, 0, 0.8), (3, 0, 1, 0.9)
    ]  # fmt: skip
    assert rows("SELECT * FROM rejections") == [(2, 1)]
    with connect() as db:  # the picture was cropped: Ann is gone from it, but stays known
        save_sightings(1, ("person",), [])(db)
    assert rows("SELECT subject_id FROM examples") == [(1,)]


def test_large_pictures_are_measured_upright_and_absurd_ones_refused(library, monkeypatch):
    exif = Image.Exif()
    exif[0x0112] = 6
    Image.new("RGB", (4000, 1000), "red").save(library / "a.jpg", exif=exif)
    assert make_copies(library / "a.jpg", 1)[:2] == (1000, 4000)
    with Image.open(copy_path(1, "large")) as im:
        assert im.size == (400, 1600)
    monkeypatch.setattr(thumbs, "MOST_PIXELS_OTHERS", 1000)
    out = io.BytesIO()
    Image.new("RGB", (100, 100)).save(out, "PNG")
    with pytest.raises(ValueError, match="too large"):
        thumbs.open_picture(out, 1600)


def test_one_model_is_downloaded_once(library, monkeypatch):
    calls = []

    def download(spec, target):
        calls.append(spec.name)
        threading.Event().wait(0.05)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(b"m")

    monkeypatch.setattr(model_files, "_download", download)
    both = [threading.Thread(target=model_files.ensure, args=("yunet.onnx",)) for _ in range(2)]
    for t in both:
        t.start()
    for t in both:
        t.join()
    assert calls == ["yunet.onnx"]
