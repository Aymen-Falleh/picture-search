"""Finds cats and dogs (YOLOX) so a pet is compared by its own crop, not by its background."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from app.model_files import ensure

SIDE = 640
STRIDES = (8, 16, 32)
KINDS = {15: "cat", 16: "dog"}  # COCO class numbers
# Curly dogs pass for sheep or teddy bears from afar: any of these is worth a closer look.
ANIMALS = [14, 15, 16, 17, 18, 19, 21, 77]  # bird, cat, dog, horse, sheep, cow, bear, teddy


@dataclass
class Pet:
    kind: str
    box: tuple[float, float, float, float]  # x, y, width, height as fractions of the picture
    score: float


def crop(image: Image.Image, box: tuple[float, float, float, float], margin: float = 0.0):
    x, y, w, h = box
    left, top = max(0, x - w * margin), max(0, y - h * margin)
    right, bottom = min(1, x + w * (1 + margin)), min(1, y + h * (1 + margin))
    a, b = int(left * image.width), int(top * image.height)
    c, d = round(right * image.width), round(bottom * image.height)
    return image.crop((a, b, max(c, a + 1), max(d, b + 1)))


class KindTeller:
    """Cat or dog, from the picture model: the detector mixes them up far more often."""

    def __init__(self) -> None:
        from app.indexing.embed import TextEmbedder

        read = TextEmbedder()
        self.cat_rather_than_dog = read("a photo of a cat") - read("a photo of a dog")

    def __call__(self, vector: np.ndarray) -> str:
        return "cat" if float(vector @ self.cat_rather_than_dog) > 0 else "dog"


class PetFinder:
    """Looks at the whole picture, then closer when something animal-like is faint in it.

    Limits measured on 60 pictures of known pets and 237 without any (docs/model-trial.md).
    """

    def __init__(self, sure: float = 0.25, sure_closer: float = 0.5, hint: float = 0.05):
        self.net = cv2.dnn.readNet(str(ensure("yolox.onnx")))
        self.sure, self.sure_closer, self.hint = sure, sure_closer, hint
        grids, strides = [], []
        for stride in STRIDES:
            n = SIDE // stride
            xv, yv = np.meshgrid(np.arange(n), np.arange(n))
            grids.append(np.stack((xv, yv), 2).reshape(-1, 2))
            strides.append(np.full((n * n, 1), stride))
        self.grids, self.strides = np.concatenate(grids), np.concatenate(strides)

    def __call__(self, rgb: np.ndarray) -> list[Pet]:
        h, w = rgb.shape[:2]
        boxes, scores, hint = self._look(rgb)
        found = self._pets(boxes, scores, self.sure, w, h)
        if found or hint < self.hint:
            return found
        side = int(max(h, w) * 0.6)
        parts = []
        for top in {0, max(0, h - side)}:
            for left in {0, max(0, w - side)}:
                near, near_scores, _ = self._look(rgb[top : top + side, left : left + side])
                parts.append((near + (left, top, 0, 0), near_scores))
        boxes, scores = (np.concatenate(p) for p in zip(*parts, strict=True))
        return self._pets(boxes, scores, self.sure_closer, w, h)

    def _look(self, rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
        """Boxes in pixels, their cat and dog scores, and the best score of any animal."""
        h, w = rgb.shape[:2]
        ratio = min(SIDE / h, SIDE / w)
        nh, nw = max(1, int(h * ratio)), max(1, int(w * ratio))
        canvas = np.full((SIDE, SIDE, 3), 114, np.float32)
        bgr = rgb[:, :, ::-1].copy()  # the color order the model was trained with
        canvas[:nh, :nw] = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)
        self.net.setInput(canvas.transpose(2, 0, 1)[None])
        out = self.net.forward(self.net.getUnconnectedOutLayersNames())[0]
        rows = out.reshape(-1, out.shape[-1])
        centre = (rows[:, :2] + self.grids) * self.strides
        size = np.exp(rows[:, 2:4]) * self.strides
        boxes = np.concatenate([centre - size / 2, size], 1) / ratio
        scores = rows[:, 4:5] * rows[:, [5 + n for n in ANIMALS]]
        pets = scores[:, [ANIMALS.index(n) for n in KINDS]]
        keep = pets.max(1) >= self.hint
        return boxes[keep], pets[keep], float(scores.max())

    def _pets(self, boxes, scores, limit: float, w: int, h: int) -> list[Pet]:
        best = scores.max(1) if len(scores) else np.zeros(0)
        kept = cv2.dnn.NMSBoxes(boxes.tolist(), best.tolist(), limit, 0.5) if len(best) else []
        kinds, pets = list(KINDS.values()), []
        for k in np.array(kept, int).reshape(-1):
            x0, y0 = np.maximum(boxes[k][:2], 0)
            x1, y1 = np.minimum(boxes[k][:2] + boxes[k][2:], (w, h))
            if x1 > x0 and y1 > y0:
                box = (x0 / w, y0 / h, (x1 - x0) / w, (y1 - y0) / h)
                pets.append(Pet(kinds[scores[k].argmax()], tuple(map(float, box)), float(best[k])))
        return pets
