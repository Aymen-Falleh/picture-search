"""Search by words, by example picture, or both."""

import threading
import time
from functools import lru_cache

import numpy as np
from PIL import Image

from app.search import rank, who, words
from app.search.library import Library
from app.search.parser import Parsed, parse


class Models:
    """The text model stays loaded once used. The picture model is loaded for one search."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._text = None

    def text(self, sentence: str) -> np.ndarray:
        with self._lock:
            if self._text is None:
                from app.indexing.embed import TextEmbedder

                self._text = lru_cache(maxsize=256)(TextEmbedder())
            return self._text(sentence)

    def image(self, image: Image.Image) -> np.ndarray:
        from app.indexing.embed import ImageEmbedder

        with self._lock:
            return ImageEmbedder()(image)

    def example(self, image: Image.Image, kind: str) -> np.ndarray | None:
        """The vector of the main face or animal of that kind in the picture."""
        from app.indexing.embed import ImageEmbedder
        from app.indexing.faces import FaceReader
        from app.indexing.pets import PetFinder, crop

        image.thumbnail((1600, 1600))
        pixels = np.asarray(image)
        with self._lock:
            if kind == "person":
                found = FaceReader()(pixels)
            else:
                found = PetFinder()(pixels)  # the user already said which animal it is
            best = clearest(found)
            if best is None:
                return None
            return best.vector if kind == "person" else ImageEmbedder()(crop(image, best.box))


def clearest(found: list):
    """The largest one the detector is sure about: a patch of clothing can look like a face."""
    sure = [f for f in found if f.score >= 0.8]
    return max(sure, key=lambda f: f.box[2] * f.box[3], default=None)


class SearchService:
    def __init__(self, models: Models | None = None):
        self.models = models or Models()
        self.library = Library()

    def ask(self, sentence: str, subjects: list[int] | None = None, mode: str = "together"):
        """Names filter the pictures; the rest of the sentence ranks what remains.

        With names already chosen, names in the sentence join them. An empty choice means the
        sentence holds no names, only words.
        """
        if subjects == []:
            asked = Parsed(" ".join(sentence.split()))
        else:
            asked = parse(sentence, who.names())
            if subjects:
                more = [i for i in asked.subjects if i not in subjects]
                asked = Parsed(asked.text, [*subjects, *more], mode)
        among = None
        if asked.mode == "together" and any(len(ids) > 1 for ids in asked.named):
            each = [who.photos_with(ids, "any") for ids in asked.named]
            among = [p for p in each[0] if all(p in others for others in each[1:])]
        elif asked.subjects:
            among = who.photos_with(asked.subjects, asked.mode)
        found = self.search(asked.text, among=among)
        return {**found, "subjects": asked.subjects, "mode": asked.mode}

    def search(
        self,
        text: str = "",
        example: np.ndarray | None = None,
        exclude: int | None = None,
        limit: int = 60,
        among: list[int] | None = None,
    ) -> dict:
        start = time.perf_counter()
        vectors = self.library.vectors()
        text = " ".join(text.split())
        described, quotes = words.split_quotes(text)
        printed = words.find(described, quotes) if text else {}
        allowed = {int(i) for i in vectors.ids} if among is None else set(among)
        if quotes:  # quoted words must be printed in the picture
            among = [p for p in (printed if among is None else among) if p in printed]
            allowed = set(among)
        hits: list[rank.Hit] = []
        closest: list[int] = []
        if len(vectors.ids) and (described or example is not None):
            ids, value, scale = self._values(vectors, described, example, exclude)
            if among is not None:
                keep = np.isin(ids, among)
                ids, value, scale = ids[keep], value[keep], rank.WITH_PEOPLE
            hits = rank.pick(ids, value, scale, limit, small_library=example is not None)
            hits = rank.add_printed(hits, printed, allowed, limit)
            closest = [] if hits else rank.closest(ids, value)
        elif among:
            hits = [rank.Hit(i, 1.0, True) for i in among if i in allowed]
            hits = rank.add_printed(hits, printed, allowed, max(limit, len(hits)))
        return {
            "query": text,
            "searched": len(vectors.ids),
            "ms": round((time.perf_counter() - start) * 1000),
            "results": [
                {"id": h.photo_id, "score": h.score, "strong": h.strong, "text": h.text}
                for h in hits
            ],
            "closest": closest,
        }

    def _values(self, vectors, text, example, exclude) -> tuple:
        ids, total, scale = vectors.ids, None, rank.TEXT
        if text:
            total = rank.fits(vectors.matrix @ self.models.text(text))
        if example is not None:
            near = rank.stand_out(vectors.matrix @ example)
            if total is None:
                total, scale = near, rank.IMAGE
            else:
                # Each side counts equally: pictures vary far more between themselves than
                # a sentence does, so both are first measured in floors.
                total = (total / rank.TEXT.floor + near / rank.IMAGE.floor) / 2 * scale.floor
        if exclude is not None:
            keep = ids != exclude
            ids, total = ids[keep], total[keep]
        return ids, total, scale

    def similar(self, photo_id: int, limit: int = 24) -> dict | None:
        vectors = self.library.vectors()
        at = np.flatnonzero(vectors.ids == photo_id)
        if not len(at):
            return None
        return self.search(example=vectors.matrix[at[0]], exclude=photo_id, limit=limit)
