"""Turns similarities into results, and says so when nothing fits.

A raw similarity means little by itself: "a violin" scores like a weak true match when there
are guitars. How far a picture stands out from the library's typical score separates the two
(measured in docs/search-quality.md).
"""

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class Scale:
    floor: float  # stand-out needed before anything counts as a match
    strong: float  # share of the best stand-out that makes a strong match
    maybe: float  # share that is still worth showing below


TEXT = Scale(floor=0.10, strong=0.75, maybe=0.60)
IMAGE = Scale(floor=0.20, strong=0.70, maybe=0.50)
# People fill the picture, so the place or action around them scores lower.
WITH_PEOPLE = Scale(floor=0.06, strong=0.75, maybe=0.60)
SMALL_LIBRARY = 20  # with fewer pictures the typical score is not reliable


@dataclass(frozen=True)
class Hit:
    photo_id: int
    score: float  # stand-out compared with the best result, 0 to 1
    strong: bool


def stand_out(similarity: np.ndarray, typical: np.ndarray | None = None) -> np.ndarray:
    return similarity - np.median(similarity if typical is None else typical)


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
    best = max(best, 1e-6)
    order = np.argsort(-value)[:limit]
    share = value[order] / best
    return [
        Hit(int(ids[i]), round(float(s), 3), bool(s >= scale.strong))
        for i, s in zip(order, share, strict=True)
        if s >= scale.maybe
    ]
