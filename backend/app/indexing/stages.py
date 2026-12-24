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


def save_sightings(photo_id: int, kinds: tuple[str, ...], found: list[tuple]):
    def save(db):
        marks = ",".join("?" * len(kinds))
        db.execute(
            f"DELETE FROM sightings WHERE photo_id=? AND kind IN ({marks})", (photo_id, *kinds)
        )
        db.executemany(
            "INSERT INTO sightings (photo_id, kind, x, y, w, h, score, vector) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [(photo_id, kind, *box, score, v.tobytes()) for kind, box, score, v in found],
        )

    return save


def load_faces():
    import numpy as np

    from app.indexing.faces import FaceReader
    from app.indexing.thumbs import open_copy

    reader = FaceReader()

    def work(photo):
        faces = reader(np.asarray(open_copy(photo["id"])))
        found = [("person", f.box, f.score, f.vector) for f in faces]
        return save_sightings(photo["id"], ("person",), found)

    return work


def load_pets():
    import numpy as np

    from app.indexing.embed import ImageEmbedder
    from app.indexing.pets import KindTeller, PetFinder, crop
    from app.indexing.thumbs import open_copy

    tell = KindTeller()  # first, so its text model is gone before the others load
    finder, embed = PetFinder(), ImageEmbedder()

    def work(photo):
        image = open_copy(photo["id"])
        found = []
        for pet in finder(np.asarray(image)):
            vector = embed(crop(image, pet.box))
            found.append((tell(vector), pet.box, pet.score, vector))
        return save_sightings(photo["id"], ("cat", "dog"), found)

    return work


def load_text():
    import numpy as np

    from app.indexing.ocr import TextReader
    from app.indexing.thumbs import open_copy

    reader = TextReader()

    def work(photo):
        text = reader(np.asarray(open_copy(photo["id"])))

        def save(db):
            db.execute("DELETE FROM ocr WHERE rowid=?", (photo["id"],))
            if text:
                db.execute("INSERT INTO ocr (rowid, text) VALUES (?, ?)", (photo["id"], text))

        return save

    return work


STAGES = [
    Stage("copies", 1, load_copies),
    Stage("embed", 1, load_embed),
    Stage("faces", 1, load_faces),
    Stage("pets", 2, load_pets),
    Stage("text", 1, load_text),
]


def build_indexer() -> Indexer:
    from app.people import assign

    return Indexer(STAGES, before=scan, after=assign)
