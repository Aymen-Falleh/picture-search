import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.indexing.pipeline import Indexer, Stage
from app.indexing.scan import scan
from app.indexing.stages import load_copies
from app.main import create_app


@pytest.fixture()
def client(library):
    app = create_app()
    app.state.indexer = Indexer([Stage("copies", 1, load_copies)], before=scan)
    with TestClient(app, base_url="http://localhost") as c:
        c.library = library
        yield c


def index(client):
    client.post("/api/index/start")
    client.app.state.indexer._thread.join(20)
    return client.get("/api/index").json()


def test_pictures_are_rotated_dated_and_served(client):
    exif = Image.Exif()
    exif[0x0112] = 6  # the camera was held sideways
    exif[0x0132] = "2024:07:14 18:30:00"
    Image.new("RGB", (800, 600), "red").save(client.library / "a.jpg", exif=exif)
    Image.new("RGBA", (50, 40), (0, 0, 0, 0)).save(client.library / "clear.png")
    (client.library / "broken.jpg").write_bytes(b"not a picture")
    assert index(client)["failed"] == 1
    found = {p["path"]: p for p in (client.get(f"/api/photos/{i}").json() for i in (1, 2, 3))}
    assert (found["a.jpg"]["width"], found["a.jpg"]["height"]) == (600, 800)
    assert found["a.jpg"]["taken_at"] == "2024-07-14T18:30:00"
    image = client.get(f"/api/photos/{found['clear.png']['id']}/image")
    assert image.headers["content-type"] == "image/webp"
    assert client.get(f"/api/photos/{found['broken.jpg']['id']}/image").status_code == 404
    assert [e["path"] for e in client.get("/api/index/errors").json()] == ["broken.jpg"]


def test_missing_photos_folder_is_reported(client):
    client.library.rmdir()
    status = index(client)
    assert status["state"] == "failed" and "not found" in status["error"]


def test_other_websites_are_refused(client):
    assert (
        client.post("/api/index/start", headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403
    )
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/photos/99").status_code == 404
