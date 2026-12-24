import io

import numpy as np
from PIL import Image

from app.db import connect
from app.space import arrange, cell_size, per_sheet
from tests.test_search import client  # noqa: F401


def near_similarity(vectors: np.ndarray, cells: np.ndarray) -> float:
    at = {tuple(c): i for i, c in enumerate(cells)}
    pairs = [(i, at[(c + 1, r)]) for i, (c, r) in enumerate(cells) if (c + 1, r) in at]
    return float(np.mean([vectors[a] @ vectors[b] for a, b in pairs]))


def test_every_picture_has_its_own_place():
    rng = np.random.default_rng(1)
    for n in (0, 1, 2, 3, 7, 50, 333):
        v = rng.normal(size=(n, 64)).astype(np.float32)
        cells, columns = arrange(v / np.maximum(1e-9, np.linalg.norm(v, axis=1, keepdims=True)))
        assert len({tuple(c) for c in cells}) == n
        assert n == 0 or cells[:, 0].max() < columns


def test_similar_pictures_are_neighbours():
    rng = np.random.default_rng(2)
    kinds = rng.normal(size=(8, 64))
    v = kinds[rng.integers(0, 8, 400)] + rng.normal(size=(400, 64)) * 0.5
    v = (v / np.linalg.norm(v, axis=1, keepdims=True)).astype(np.float32)
    cells, _ = arrange(v)
    average = float((v @ v.T).mean())
    assert near_similarity(v, cells) > average + 0.5


def test_sheets_grow_with_the_library():
    assert (cell_size(300), per_sheet(300)) == (128, 256)
    assert (cell_size(2000), per_sheet(2000)) == (64, 1024)


def test_space_and_sheet(client, tmp_path):  # noqa: F811
    with connect() as db:
        db.execute("UPDATE photos SET width=40, height=20")
    space = client.get("/api/space").json()
    placed = {p[0] for p in space["places"]}
    drawn = {i for s in space["sheets"] for i in s["photos"]}
    assert placed and placed <= drawn
    got = client.get(f"/api/space/sheets/{space['sheets'][0]['key']}")
    assert Image.open(io.BytesIO(got.content)).size == (2048, 2048)
    assert client.get("/api/space/sheets/..%2F..%2Fapp.db").status_code == 404
    assert client.get("/api/space/sheets/unknown").status_code == 404
