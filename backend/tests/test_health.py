from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app


def test_health_and_static_page(tmp_path, monkeypatch):
    (tmp_path / "index.html").write_text("<div id='root'></div>")
    monkeypatch.setenv("STATIC_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        client = TestClient(create_app(), base_url="http://localhost")
        assert client.get("/api/health").json() == {"status": "ok"}
        assert "root" in client.get("/").text
    finally:
        get_settings.cache_clear()
