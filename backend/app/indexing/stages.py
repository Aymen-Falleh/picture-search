"""The indexing stages, in order. Each loads its model only when there is work."""

from app.config import get_settings
from app.indexing.pipeline import Indexer, Stage
from app.indexing.scan import scan


def load_copies():
    from app.indexing.thumbs import make_copies

    def work(photo):
        width, height, taken = make_copies(get_settings().photos_dir / photo["path"], photo["id"])
        return lambda db: db.execute(
            "UPDATE photos SET width=?, height=?, taken_at=? WHERE id=?",
            (width, height, taken, photo["id"]),
        )

    return work


def load_embed():
    from app.indexing.embed import ImageEmbedder
    from app.indexing.thumbs import open_copy

    model = ImageEmbedder()

    def work(photo):
        vector = model(open_copy(photo["id"])).tobytes()
        return lambda db: db.execute(
            "INSERT OR REPLACE INTO embeddings (photo_id, vector) VALUES (?, ?)",
            (photo["id"], vector),
        )

    return work


STAGES = [Stage("copies", 1, load_copies), Stage("embed", 1, load_embed)]


def build_indexer() -> Indexer:
    return Indexer(STAGES, before=scan)
