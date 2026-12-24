"""Turns similarities into results, and says so when nothing fits.

Neither number is enough alone. The raw similarity of "a violin" looks like a weak match when there
are guitars. How far a picture stands out from the typical one punishes short words, and things that
are common in the library. A blend of both separates best (measured in docs/search-quality.md).
"""

from dataclasses import dataclass, replace

import numpy as np


@dataclass(frozen=True)
class Scale:
    floor: float  # stand-out needed before anything counts as a match
    strong: float  # share of the best stand-out that makes a strong match
    maybe: float  # share that is still worth showing below


TEXT = Scale(floor=0.072, strong=0.72, maybe=0.60)
IMAGE = Scale(floor=0.20, strong=0.70, maybe=0.50)
# People fill the picture, so the place or action around them scores lower.
WITH_PEOPLE = Scale(floor=0.043, strong=0.72, maybe=0.60)
SMALL_LIBRARY = 20  # with fewer pictures nothing can stand out reliably


@dataclass(frozen=True)
class Hit:
    photo_id: int
    score: float  # stand-out compared with the best result, 0 to 1
    strong: bool
    text: str | None = None  # the printed words that matched


def stand_out(similarity: np.ndarray, typical: np.ndarray | None = None) -> np.ndarray:
    return similarity - np.median(similarity if typical is None else typical)


def fits(similarity: np.ndarray) -> np.ndarray:
    """How well each picture fits a sentence."""
    return similarity - 0.35 * np.median(similarity)


def closest(ids: np.ndarray, value: np.ndarray, count: int = 6) -> list[int]:
    """Offered, clearly labelled, when nothing is a good match."""
    return [int(ids[i]) for i in np.argsort(-value)[:count]]


def pick(
    ids: np.ndarray, value: np.ndarray, scale: Scale, limit: int, small_library: bool = True
) -> list[Hit]:
    if not len(ids):
        return []
    best = float(value.max())
    if best < scale.floor and not (small_library and len(ids) < SMALL_LIBRARY):
        return []
    if best <= 0:  # a picture alone cannot stand out: show it without calling it a match
        return [Hit(int(i), 1.0, False) for i in ids[:limit]]
    order = np.argsort(-value)[:limit]
    share = value[order] / best
    return [
        Hit(int(ids[i]), round(float(s), 3), bool(s >= scale.strong))
        for i, s in zip(order, share, strict=True)
        if s >= scale.maybe
    ]


def add_printed(hits: list[Hit], printed: dict, allowed: set[int], limit: int) -> list[Hit]:
    """Joins pictures that look right with pictures whose printed text matches.

    One matching word among many is a hint; all of the words, or several, are a result.
    """
    found = {h.photo_id: h for h in hits}
    totals = {h.photo_id: h.score for h in hits}
    for photo, words in printed.items():
        if photo not in allowed:
            continue
        looks = found.get(photo)
        if looks is None and words.coverage < 1 and words.matched < 2:
            continue
        several = words.matched >= 2
        totals[photo] = totals.get(photo, 0) + words.coverage * (1 if several else 0.5)
        strong = (looks is not None and looks.strong) or (several and words.coverage >= 0.5)
        found[photo] = Hit(photo, 0, strong or words.coverage == 1, words.snippet)
    best = max(totals.values(), default=1) or 1
    order = sorted(found, key=lambda p: -totals[p])[:limit]
    return [replace(found[p], score=round(totals[p] / best, 3)) for p in order]
