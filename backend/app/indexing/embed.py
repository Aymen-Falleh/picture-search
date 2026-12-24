"""SigLIP: puts pictures and sentences in the same vector space."""

import re

import numpy as np
import onnxruntime as ort
from PIL import Image
from tokenizers import Tokenizer

from app.model_files import ensure

TEXT_LENGTH = 64  # SigLIP was trained with fixed-length padded text
PAD_ID = 1
THREADS = 4


def session(path) -> ort.InferenceSession:
    options = ort.SessionOptions()
    options.intra_op_num_threads = THREADS
    options.enable_cpu_mem_arena = False  # gives memory back between pictures
    return ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])


def unit(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class ImageEmbedder:
    def __init__(self, model: str = "siglip-vision-int8.onnx"):
        self.session = session(ensure(model))

    def __call__(self, image: Image.Image) -> np.ndarray:
        small = image.convert("RGB").resize((224, 224), Image.Resampling.BICUBIC)
        pixels = (np.asarray(small, np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        out = self.session.run(["pooler_output"], {"pixel_values": pixels})[0]
        return unit(out)[0].astype(np.float32)


class TextEmbedder:
    def __init__(self, model: str = "siglip-text-int8.onnx"):
        self.session = session(ensure(model))
        self.tokenizer = Tokenizer.from_file(str(ensure("siglip-tokenizer.json")))

    def tokens(self, text: str) -> np.ndarray:
        clean = " ".join(re.sub(r"[^\w\s]", "", text.lower()).split())
        ids = [i for i in self.tokenizer.encode(clean).ids if i != PAD_ID][: TEXT_LENGTH - 1]
        return np.array([ids + [PAD_ID] * (TEXT_LENGTH - len(ids))], np.int64)

    def __call__(self, text: str) -> np.ndarray:
        out = self.session.run(["pooler_output"], {"input_ids": self.tokens(text)})[0]
        return unit(out)[0].astype(np.float32)
