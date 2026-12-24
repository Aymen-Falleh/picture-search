import pytest

from app.config import get_settings
from app.db import init_db


@pytest.fixture()
def library(tmp_path, monkeypatch):
    """An empty photos folder with its own database."""
    photos = tmp_path / "photos"
    photos.mkdir()
    monkeypatch.setenv("PHOTOS_DIR", str(photos))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("STATIC_DIR", str(tmp_path / "none"))
    get_settings.cache_clear()
    init_db()
    yield photos
    get_settings.cache_clear()
