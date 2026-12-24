"""Reads printed text in pictures with RapidOCR. Its small models ship inside the package."""

import numpy as np

MIN_SCORE = 0.6
MAX_CHARS = 20_000


class TextReader:
    def __init__(self) -> None:
        from rapidocr import RapidOCR

        self.engine = RapidOCR(
            params={
                "Global.log_level": "error",
                "Global.text_score": MIN_SCORE,
                "EngineConfig.onnxruntime.intra_op_num_threads": 4,
            }
        )

    def __call__(self, rgb: np.ndarray) -> str:
        result = self.engine(rgb[:, :, ::-1])  # it expects OpenCV's blue-green-red order
        return "\n".join(result.txts or ())[:MAX_CHARS]
