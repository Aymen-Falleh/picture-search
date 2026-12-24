"""Finds cats and dogs (YOLOX) so a pet is compared by its own crop, not by its background."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from app.model_files import ensure

SIDE = 640
STRIDES = (8, 16, 32)
KINDS = {15: "cat", 16: "dog"}  # COCO class numbers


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


class PetFinder:
    def __init__(self, min_score: float = 0.45):
        self.net = cv2.dnn.readNet(str(ensure("yolox.onnx")))
        self.min_score = min_score
        grids, strides = [], []
        for stride in STRIDES:
            n = SIDE // stride
            xv, yv = np.meshgrid(np.arange(n), np.arange(n))
            grids.append(np.stack((xv, yv), 2).reshape(-1, 2))
            strides.append(np.full((n * n, 1), stride))
        self.grids, self.strides = np.concatenate(grids), np.concatenate(strides)

    def __call__(self, rgb: np.ndarray) -> list[Pet]:
        h, w = rgb.shape[:2]
        ratio = min(SIDE / h, SIDE / w)
        nh, nw = int(h * ratio), int(w * ratio)
        canvas = np.full((SIDE, SIDE, 3), 114, np.float32)
        canvas[:nh, :nw] = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_LINEAR)
        self.net.setInput(canvas.transpose(2, 0, 1)[None])
        out = self.net.forward(self.net.getUnconnectedOutLayersNames())[0]
        rows = out.reshape(-1, out.shape[-1])
        centre = (rows[:, :2] + self.grids) * self.strides
        size = np.exp(rows[:, 2:4]) * self.strides
        pets = []
        for number, kind in KINDS.items():
            scores = rows[:, 4] * rows[:, 5 + number]
            pick = np.flatnonzero(scores >= self.min_score)
            boxes = np.concatenate([centre[pick] - size[pick] / 2, size[pick]], 1)
            kept = cv2.dnn.NMSBoxes(boxes.tolist(), scores[pick].tolist(), self.min_score, 0.5)
            for k in np.array(kept, int).reshape(-1):
                x0, y0 = np.maximum(boxes[k][:2], 0)
                x1, y1 = np.minimum(boxes[k][:2] + boxes[k][2:], (nw, nh))
                if x1 > x0 and y1 > y0:
                    box = (x0 / nw, y0 / nh, (x1 - x0) / nw, (y1 - y0) / nh)
                    pets.append(Pet(kind, tuple(map(float, box)), float(scores[pick][k])))
        return pets
