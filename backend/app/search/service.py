"""Search by words, by example picture, or both."""

import threading
import time
from functools import lru_cache

import numpy as np
from PIL import Image

from app.search import rank
from app.search.library import Library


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


class SearchService:
    def __init__(self, models: Models | None = None):
        self.models = models or Models()
        self.library = Library()

    def search(
        self,
        text: str = "",
        example: np.ndarray | None = None,
        exclude: int | None = None,
        limit: int = 60,
    ) -> dict:
        start = time.perf_counter()
        vectors = self.library.vectors()
        text = " ".join(text.split())
        hits: list[rank.Hit] = []
        if len(vectors.ids) and (text or example is not None):
            hits = self._rank(vectors, text, example, exclude, limit)
        return {
            "query": text,
            "searched": len(vectors.ids),
            "ms": round((time.perf_counter() - start) * 1000),
            "results": [{"id": h.photo_id, "score": h.score, "strong": h.strong} for h in hits],
        }

    def _rank(self, vectors, text, example, exclude, limit) -> list[rank.Hit]:
        ids, total, scale = vectors.ids, None, rank.TEXT
        if text:
            total = rank.stand_out(vectors.matrix @ self.models.text(text))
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
        return rank.pick(ids, total, scale, limit)

    def similar(self, photo_id: int, limit: int = 24) -> dict | None:
        vectors = self.library.vectors()
        at = np.flatnonzero(vectors.ids == photo_id)
        if not len(at):
            return None
        return self.search(example=vectors.matrix[at[0]], exclude=photo_id, limit=limit)
