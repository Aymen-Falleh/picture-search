"""Face detection (YuNet) and face vectors (SFace), both through OpenCV."""

from dataclasses import dataclass

import cv2
import numpy as np

from app.indexing.embed import unit
from app.model_files import ensure

MAX_SIDE = 1280


@dataclass
class Face:
    box: tuple[float, float, float, float]  # x, y, width, height as fractions of the picture
    score: float
    vector: np.ndarray


class FaceReader:
    # Below 0.7 the detector mostly sees faces in fists, sleeves, cats and the backs of heads.
    def __init__(self, min_score: float = 0.7, min_pixels: int = 20):
        self.detector = cv2.FaceDetectorYN.create(
            str(ensure("yunet.onnx")), "", (320, 320), min_score, 0.3, 200
        )
        self.recognizer = cv2.FaceRecognizerSF.create(str(ensure("sface.onnx")), "")
        self.min_pixels = min_pixels

    def __call__(self, rgb: np.ndarray) -> list[Face]:
        image = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        scale = min(1.0, MAX_SIDE / max(image.shape[:2]))
        if scale < 1:
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        h, w = image.shape[:2]
        self.detector.setInputSize((w, h))
        _, rows = self.detector.detect(image)
        faces = []
        for row in rows if rows is not None else []:
            if min(row[2], row[3]) < self.min_pixels:
                continue
            crop = self.recognizer.alignCrop(image, row)
            vector = unit(self.recognizer.feature(crop).reshape(-1)).astype(np.float32)
            x, y, bw, bh = (float(v) for v in row[:4])
            faces.append(Face((x / w, y / h, bw / w, bh / h), float(row[-1]), vector))
        return faces
