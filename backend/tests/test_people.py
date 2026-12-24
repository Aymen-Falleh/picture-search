import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.db import connect, init_db
from app.main import create_app
from app.search.service import SearchService

FACES = {"ann": 0, "bob": 1, "cat": 2, "other": 3}


def face(who: str, own: int, likeness: float = 0.9) -> np.ndarray:
    v = np.zeros(768, np.float32)
    v[FACES[who]] = likeness
    v[100 + own] = np.sqrt(1 - likeness**2)
    return v


class FakeModels:
    def example(self, image, kind):
        return face("ann", 400)


@pytest.fixture()
def client(library):
    app = create_app()
    app.state.search = SearchService(FakeModels())
    with TestClient(app, base_url="http://localhost") as c:
        yield c


def photo(i: int, *people: str) -> list[int]:
    ids = []
    with connect() as db:
        db.execute("INSERT INTO photos VALUES (?, ?, ?, 1, 1, 1, 1, NULL, 0)", (i, f"{i}", str(i)))
        for n, who in enumerate(people):
            kind = "cat" if who == "cat" else "person"
            ids.append(
                db.execute(
                    "INSERT INTO sightings (photo_id, kind, x, y, w, h, score, vector) "
                    "VALUES (?, ?, 0, 0, 0.1, 0.1, 0.9, ?)",
                    (i, kind, face(who, i * 10 + n).tobytes()),
                ).lastrowid
            )
    return ids


def found(client, text, **more):
    r = client.post("/api/search", json={"text": text, **more})
    assert r.status_code == 200, r.text
    return sorted(x["id"] for x in r.json()["results"])


@pytest.fixture()
def family(client):
    """1: Ann. 2: Ann and Bob. 3: Bob. 4: Ann, Bob and a stranger. 5: stranger."""
    a = photo(1, "ann")[0]
    b = photo(2, "ann", "bob")[1]
    for i, people in ((3, ["bob"]), (4, ["ann", "bob", "other"]), (5, ["other"])):
        photo(i, *people)
    ann = client.post("/api/subjects", json={"name": "Ann", "aliases": ["me"], "sightings": [a]})
    bob = client.post("/api/subjects", json={"name": "Bob", "sightings": [b]})
    return ann.json()["id"], bob.json()["id"]


def test_one_named_face_finds_the_others(client, family):
    assert found(client, "Ann") == found(client, "me") == [1, 2, 4]


def test_together_any_and_only(client, family):
    assert found(client, "me and Bob") == [2, 4]
    assert found(client, "Ann or Bob") == [1, 2, 3, 4]
    assert found(client, "only Ann") == [1]
    assert found(client, "just me and Bob") == [2]
    assert found(client, "", subjects=list(family), mode="only") == [2]


def test_a_rejected_face_stays_rejected(client, family):
    wrong = next(
        s for s in client.get("/api/photos/4").json()["sightings"] if s["subject_id"] == family[0]
    )
    client.post(f"/api/sightings/{wrong['id']}/assign", json={"subject_id": None})
    assert found(client, "Ann") == [1, 2]
    client.post("/api/subjects", json={"name": "Zoe"})  # recomputes every match
    assert found(client, "Ann") == [1, 2]


def test_one_person_is_named_once_per_picture(client, family):
    photo(6, "ann", "ann")
    client.post(f"/api/subjects/{family[0]}/examples", files={"file": ("a.png", png())})
    people = [s["subject_id"] for s in client.get("/api/photos/6").json()["sightings"]]
    assert sorted(p is None for p in people) == [False, True]


def png() -> bytes:
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new("RGB", (40, 40)).save(out, "PNG")
    return out.getvalue()


def test_an_example_picture_is_enough(client):
    photo(1, "ann")
    photo(2, "bob")
    ann = client.post("/api/subjects", json={"name": "Ann"}).json()["id"]
    r = client.post(f"/api/subjects/{ann}/examples", files={"file": ("a.png", png())})
    assert r.json() == {"photos": 1}
    assert found(client, "Ann") == [1]


def test_deleting_forgets_everything_about_someone(client, family):
    assert client.delete(f"/api/subjects/{family[0]}").status_code == 204
    with connect() as db:
        left = [
            db.execute(f"SELECT count(*) FROM {t} WHERE subject_id=?", (family[0],)).fetchone()[0]
            for t in ("sightings", "examples", "aliases", "rejections")
        ]
    assert left == [0, 0, 0, 0]
    assert found(client, "Bob") == [2, 3, 4]


def test_names_must_be_clear(client, family):
    assert client.post("/api/subjects", json={"name": "ann"}).status_code == 409
    assert client.post("/api/subjects", json={"name": "ME"}).status_code == 409
    assert client.patch(f"/api/subjects/{family[1]}", json={"aliases": ["me"]}).status_code == 409
    assert client.post("/api/search", json={"text": " "}).status_code == 422


def test_groups_and_merge(client, family):
    assert [g["photos"] for g in client.get("/api/groups").json()] == [2]
    ids = client.get("/api/groups").json()[0]["sightings"]
    new = client.post("/api/subjects", json={"name": "Annie", "sightings": ids}).json()["id"]
    assert client.get("/api/groups").json() == []
    assert client.post(f"/api/subjects/{family[0]}/merge/{new}").status_code == 200
    assert found(client, "Annie") == found(client, "Ann") == [1, 2, 4, 5]


def test_a_cat_is_not_a_person(client, family):
    cat = photo(7, "cat", "ann")[0]
    bad = {"subject_id": family[0]}
    assert client.post(f"/api/sightings/{cat}/assign", json=bad).status_code == 422
    client.post("/api/subjects", json={"name": "Miso", "kind": "cat", "sightings": [cat]})
    assert found(client, "my cat") == found(client, "Miso") == [7]


def test_a_doubtful_detection_is_not_used_as_an_example():
    from app.indexing.faces import Face
    from app.search.service import clearest

    patch = Face((0, 0, 0.5, 0.5), 0.62, face("bob", 1))
    real = Face((0, 0, 0.4, 0.4), 0.94, face("ann", 1))
    assert clearest([patch, real]) is real
    assert clearest([patch]) is None


def test_colors_are_not_shared_while_some_are_free(client, family):
    ann, bob = family
    colors = {s["id"]: s["color"] for s in client.get("/api/subjects").json()}
    assert colors[ann] != colors[bob]
    client.delete(f"/api/subjects/{ann}")
    new = client.post("/api/subjects", json={"name": "Cleo"}).json()["id"]
    after = {s["id"]: s["color"] for s in client.get("/api/subjects").json()}
    assert after[bob] == colors[bob] and after[new] == colors[ann]


def test_a_library_from_before_colors_still_opens(client, family):
    with connect() as db:
        db.execute("ALTER TABLE subjects DROP COLUMN color")
    init_db()
    assert sorted(s["color"] for s in client.get("/api/subjects").json()) == [0, 1]


def test_a_wrong_detection_can_be_dismissed(client, family):
    seen = client.get("/api/photos/4").json()["sightings"]
    assert client.delete(f"/api/sightings/{seen[0]['id']}").status_code == 204
    left = client.get("/api/photos/4").json()["sightings"]
    assert seen[0]["id"] not in {s["id"] for s in left} and len(left) == len(seen) - 1
    assert client.delete(f"/api/sightings/{seen[0]['id']}").status_code == 404


def test_names_in_the_words_join_the_chosen_ones(client, family):
    ann, bob = family
    more = client.post("/api/search", json={"text": "bob", "subjects": [ann]}).json()
    assert sorted(more["subjects"]) == sorted([ann, bob])
    assert sorted(r["id"] for r in more["results"]) == [2, 4]


def test_any_of_several_cats_counts_as_my_cat(client, family):
    for i, name in ((10, "Miso"), (11, "Tofu")):
        cat = photo(i, "ann", "cat")[1]
        with connect() as db:  # two cats that look nothing alike
            db.execute(
                "UPDATE sightings SET vector=? WHERE id=?", (face("other", i).tobytes(), cat)
            )
        client.post("/api/subjects", json={"name": name, "kind": "cat", "sightings": [cat]})
    client.patch(f"/api/subjects/{family[0]}", json={"aliases": ["me"]})
    assert set(found(client, "me and my cat")) >= {10, 11}
    assert 1 not in found(client, "me and my cat")


def test_merging_keeps_what_was_refused(client, family):
    ann, bob = family
    stranger = next(
        s for s in client.get("/api/photos/5").json()["sightings"] if s["kind"] == "person"
    )
    with connect() as db:
        db.execute("INSERT INTO rejections VALUES (?, ?)", (stranger["id"], bob))
    client.post(f"/api/subjects/{ann}/merge/{bob}")
    with connect() as db:
        assert db.execute("SELECT subject_id FROM rejections").fetchone()[0] == ann


def test_other_sites_are_refused(client):
    refused = {"Origin": "https://evil.example"}
    assert client.post("/api/index/pause", headers=refused).status_code == 403
    assert client.get("/api/photos", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/api/photos", headers={"Host": "evil.example"}).status_code == 400
    own = client.get("/api/photos", headers={"Origin": "http://localhost"})
    assert own.status_code == 200 and "frame-ancestors" in own.headers["content-security-policy"]
    assert client.get("/redoc").status_code == 404 and client.get("/api/docs").status_code == 404
