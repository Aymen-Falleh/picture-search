import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.db import connect
from app.main import create_app
from app.search import rank
from app.search.service import SearchService

SIZE = 768


def axis(i: int) -> np.ndarray:
    v = np.zeros(SIZE, np.float32)
    v[i] = 1
    return v


def about(topic: int, own: int) -> np.ndarray:
    """A picture partly about a topic, partly unlike any other picture."""
    return 0.6 * axis(topic) + 0.8 * axis(own)


TOPICS = {"cat": 0, "beach": 1, "violin": 2}


class FakeModels:
    def text(self, sentence):
        return axis(TOPICS[sentence])

    def image(self, image):
        return axis(TOPICS["beach"])


@pytest.fixture()
def client(library):
    app = create_app()
    app.state.search = SearchService(FakeModels())
    with TestClient(app, base_url="http://localhost") as c:
        for i in range(1, 41):
            add(i, about(0, i + 10) if i <= 3 else about(1, i + 10) if i <= 8 else axis(i + 10))
        yield c


def add(i, vector):
    with connect() as db:
        db.execute("INSERT INTO photos VALUES (?, ?, ?, 1, 1, 1, 1, NULL, 0)", (i, f"{i}.jpg", i))
        db.execute("INSERT INTO embeddings (photo_id, vector) VALUES (?, ?)", (i, vector.tobytes()))


def ids(response):
    assert response.status_code == 200, response.text
    return sorted(r["id"] for r in response.json()["results"])


def test_words_find_the_right_pictures(client):
    assert ids(client.post("/api/search", json={"text": " cat "})) == [1, 2, 3]


def test_nothing_is_returned_when_nothing_fits(client):
    response = client.post("/api/search", json={"text": "violin"})
    assert ids(response) == []
    assert len(response.json()["closest"]) == 6
    assert client.post("/api/search", json={"text": "cat"}).json()["closest"] == []


def test_new_and_hidden_pictures_are_noticed(client):
    client.post("/api/search", json={"text": "cat"})
    add(41, about(0, 51))
    with connect() as db:
        db.execute("UPDATE photos SET missing = 1 WHERE id = 1")
    assert ids(client.post("/api/search", json={"text": "cat"})) == [2, 3, 41]


def test_example_picture_and_similar(client):
    out = io.BytesIO()
    Image.new("RGB", (30, 30)).save(out, "PNG")
    files = {"file": ("x.png", out.getvalue())}
    assert ids(client.post("/api/search/image", files=files)) == [4, 5, 6, 7, 8]
    assert ids(client.get("/api/photos/4/similar")) == [5, 6, 7, 8]
    assert client.get("/api/photos/999/similar").status_code == 404
    assert client.post("/api/search/image", files={"file": ("x", b"nope")}).status_code == 415


def test_empty_library_and_empty_text(library):
    app = create_app()
    app.state.search = SearchService(FakeModels())
    with TestClient(app, base_url="http://localhost") as c:
        assert ids(c.post("/api/search", json={"text": "cat"})) == []
        assert c.post("/api/search", json={"text": ""}).status_code == 422


def test_weaker_matches_are_marked():
    hits = rank.pick(np.arange(30), np.r_[0.2, 0.13, np.zeros(28)], rank.TEXT, 60)
    assert [(h.photo_id, h.strong) for h in hits] == [(0, True), (1, False)]
