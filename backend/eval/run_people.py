"""Scores people search with the app's own code: 3 portraits each, then "find this person".

Who is in a picture comes from Commons categories, which miss some people and include others
who are not visible, so real accuracy is somewhat better than the numbers printed here.
"""

import json
import shutil
import tempfile
from pathlib import Path

from eval.index_testset import ROOT, use_test_library

use_test_library()

import itertools
import os

from app.db import connect, init_db


def main() -> None:
    truth = json.loads((ROOT / "testset" / "people.json").read_text())["pictures"]
    manifest = {e["file"]: e for e in json.loads((ROOT / "testset" / "manifest.json").read_text())}
    with tempfile.TemporaryDirectory() as tmp:  # names given here must not stay in the library
        with connect() as db:
            db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        shutil.copy(ROOT / "data" / "test" / "app.db", Path(tmp) / "app.db")
        os.environ["DATA_DIR"] = tmp
        from app.config import get_settings

        get_settings.cache_clear()
        init_db()  # brings an older copy up to date
        score(truth, manifest)


def score(truth: dict, manifest: dict) -> None:
    from app.people import assign
    from app.search.who import photos_with

    with connect() as db:
        photo = {r["path"]: r["id"] for r in db.execute("SELECT id, path FROM photos")}
        faced = {r[0] for r in db.execute("SELECT photo_id FROM sightings WHERE kind='person'")}
        people = {}
        for file, entry in manifest.items():
            for group in entry["groups"]:
                if not group.startswith("portrait-"):
                    continue
                name = group.removeprefix("portrait-")
                if name not in people:
                    people[name] = db.execute(
                        "INSERT INTO subjects (name, kind) VALUES (?, 'person')", (name,)
                    ).lastrowid
                best = db.execute(
                    "SELECT vector FROM sightings WHERE photo_id=? AND kind='person' AND score>=0.8 "
                    "ORDER BY w * h DESC LIMIT 1",
                    (photo[file],),
                ).fetchone()
                db.execute(
                    "INSERT INTO examples (subject_id, vector) VALUES (?, ?)",
                    (people[name], best["vector"]),
                )
    assign()
    path = {i: p for p, i in photo.items()}
    test = {
        photo[f]: {n.split()[-1].lower() for n in who} for f, who in truth.items() if f in photo
    }
    test = {i: who for i, who in test.items() if i in faced}
    right = shown = expected = 0
    for name, subject in people.items():
        got = {i for i in photos_with([subject], "any") if i in test}
        real = {i for i, who in test.items() if name in who}
        right, shown, expected = right + len(got & real), shown + len(got), expected + len(real)
        print(f"{name}: {len(got & real)}/{len(got)} correct, {len(got & real)}/{len(real)} found")
        for i in sorted(got - real):
            print("   not in the Commons names:", manifest[path[i]]["title"][5:85])
    print(f"all: {right / shown:.0%} correct, {right / expected:.0%} found")
    names = list(people)
    for a, b in itertools.pairwise(names):
        got = {i for i in photos_with([people[a], people[b]], "together") if i in test}
        real = {i for i, who in test.items() if {a, b} <= who}
        print(f"{a} and {b} together: {len(got & real)}/{len(got)} correct, of {len(real)}")


if __name__ == "__main__":
    main()
