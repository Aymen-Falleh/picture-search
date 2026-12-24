"""Places every picture in the 3D space, with similar pictures next to each other."""

import hashlib
import math

import numpy as np
from PIL import Image

from app.config import get_settings
from app.db import connect
from app.indexing.thumbs import copy_path

SHEET = 2048  # pixels; every graphics chip accepts this size


def cell_size(count: int) -> int:
    """Small libraries get sharper sheets; large ones must not fill the graphics memory."""
    return 128 if count <= 512 else 64


def per_sheet(count: int) -> int:
    return (SHEET // cell_size(count)) ** 2


def arrange(vectors: np.ndarray, rounds: int = 160) -> tuple[np.ndarray, int]:
    """A cell (column, row) for each picture on a wide grid, and the number of columns.

    Starts from the two directions in which pictures differ most, then swaps pairs whenever
    both together end up closer to the pictures around them.
    """
    n = len(vectors)
    columns = max(1, math.ceil(math.sqrt(n * 2)))
    rows = math.ceil(n / columns)
    if n < 3:
        return np.array([[i, 0] for i in range(n)]).reshape(n, 2), columns

    centred = vectors - vectors.mean(axis=0)
    _, directions = np.linalg.eigh(centred.T @ centred)
    features = centred @ directions[:, ::-1][:, :48]
    features /= np.linalg.norm(features, axis=1, keepdims=True) + 1e-9

    # `grid[cell]` is the picture in that cell; cells after the last picture stay empty (-1).
    grid = np.full(rows * columns, -1)
    by_row = np.argsort(features[:, 1], kind="stable")
    for r in range(rows):
        line = by_row[r * columns : (r + 1) * columns]
        grid[r * columns : r * columns + len(line)] = line[
            np.argsort(features[line, 0], kind="stable")
        ]

    rng = np.random.default_rng(7)
    for step in range(rounds):
        reach = max(1, round(columns / 4 * (1 - step / rounds) ** 2))
        around = _blur(features, grid, rows, columns, reach)
        order = rng.permutation(n)
        a, b = order[: n // 2], order[n // 2 : n // 2 * 2]
        pa, pb = features[grid[a]], features[grid[b]]
        stay = (pa * around[a]).sum(1) + (pb * around[b]).sum(1)
        swap = (pa * around[b]).sum(1) + (pb * around[a]).sum(1)
        better = swap > stay
        grid[a[better]], grid[b[better]] = grid[b[better]], grid[a[better]]

    cells = np.empty((n, 2), int)
    filled = np.arange(n)
    cells[grid[filled]] = np.stack([filled % columns, filled // columns], axis=1)
    return cells, columns


def _blur(features, grid, rows, columns, reach) -> np.ndarray:
    """What the pictures around each cell look like on average, without that cell's own."""
    size = 2 * reach + 1
    field = np.zeros((rows + 2 * reach + 1, columns + 2 * reach + 1, features.shape[1]), np.float32)
    filled = np.flatnonzero(grid >= 0)
    r, c = filled // columns, filled % columns
    field[r + reach + 1, c + reach + 1] = features[grid[filled]]
    total = field.cumsum(axis=0).cumsum(axis=1)
    total = np.pad(total, ((0, reach), (0, reach), (0, 0)), mode="edge")
    box = (
        total[size:, size:] - total[:-size, size:] - total[size:, :-size] + total[:-size, :-size]
    )[:rows, :columns].reshape(rows * columns, -1)
    box[filled] -= features[grid[filled]]
    return box / (np.linalg.norm(box, axis=1, keepdims=True) + 1e-9)


class Space:
    """Keeps the last arrangement until the library changes."""

    def __init__(self) -> None:
        self._for: object = None
        self._places: dict = {}

    def places(self, vectors) -> dict:
        if self._for is not vectors:
            cells, columns = arrange(vectors.matrix) if len(vectors.ids) else ([], 1)
            places = [
                [int(i), int(c), int(r)] for i, (c, r) in zip(vectors.ids, cells, strict=True)
            ]
            self._for, self._places = vectors, {"columns": columns, "places": places}
        return self._places


def sheets() -> dict:
    """Which picture sits in which cell of which sheet."""
    with connect() as db:
        rows = db.execute(
            "SELECT id, hash FROM photos WHERE missing=0 AND width IS NOT NULL ORDER BY id"
        ).fetchall()
    size, each = cell_size(len(rows)), per_sheet(len(rows))
    parts = [rows[i : i + each] for i in range(0, len(rows), each)]
    return {
        "cell": size,
        "size": SHEET,
        "sheets": [{"key": _key(part, size), "photos": [r["id"] for r in part]} for part in parts],
    }


def _key(part, size: int) -> str:
    text = f"{size}|" + "|".join(f"{r['id']}:{r['hash']}" for r in part)
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def sheet_file(key: str):
    """The sheet with this key, made on first use. None if the library has no such sheet."""
    layout = sheets()
    part = next((s for s in layout["sheets"] if s["key"] == key), None)
    if part is None:
        return None
    folder = get_settings().data_dir / "sheets"
    path = folder / f"{key}.webp"
    if path.exists():
        return path
    folder.mkdir(parents=True, exist_ok=True)
    size, across = layout["cell"], SHEET // layout["cell"]
    sheet = Image.new("RGB", (SHEET, SHEET))
    for i, photo in enumerate(part["photos"]):
        source = copy_path(photo, "thumb")
        if source.exists():
            with Image.open(source) as im:
                # Stretched to fill its cell; the 3D view restores the proportions.
                small = im.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
            sheet.paste(small, (i % across * size, i // across * size))
    part_file = path.with_suffix(".part")
    sheet.save(part_file, "WEBP", quality=80, method=2)
    part_file.replace(path)
    wanted = {f"{s['key']}.webp" for s in layout["sheets"]}
    for old in folder.glob("*.webp"):
        if old.name not in wanted:
            old.unlink(missing_ok=True)
    return path
