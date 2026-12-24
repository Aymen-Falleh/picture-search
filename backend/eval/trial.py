"""Model trial: accuracy, speed and memory of each local model on the test pictures.

    uv run python -m eval.trial embed|search|faces|pets

Vectors are kept in data/trial so an interrupted run continues where it stopped.
"""

import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "testset" / "images"
OUT = ROOT / "data" / "trial"

# group -> a sentence someone could type
QUERIES = {
    "cat-sofa": "a cat on a sofa",
    "cat-tuxedo": "a black and white cat",
    "cat-ginger": "an orange cat",
    "dog-beach": "a dog on the beach",
    "beach-sunset": "sunset at the beach",
    "snow-mountain": "a snowy mountain",
    "city-night": "a city skyline at night",
    "bicycle": "a parked bicycle",
    "birthday-cake": "a birthday cake with candles",
    "pizza": "a pizza",
    "red-car": "a red car",
    "forest-path": "a path through an autumn forest",
    "books": "shelves full of books",
    "guitar": "an acoustic guitar",
    "chart": "a bar chart",
    "diagram": "a labelled diagram",
    "sign": "a street sign",
}


def pictures() -> list[dict]:
    entries = json.loads((ROOT / "testset" / "manifest.json").read_text())
    return [e for e in entries if (IMAGES / e["file"]).exists()]


def load(entry: dict) -> Image.Image:
    with Image.open(IMAGES / entry["file"]) as im:
        return ImageOps.exif_transpose(im).convert("RGB")


def report(label: str, times: list[float]) -> None:
    ms = np.array(times) * 1000
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    if len(ms):
        print(
            f"{label}: {len(ms)} runs, median {np.median(ms):.0f} ms, p95 "
            f"{np.percentile(ms, 95):.0f} ms, peak memory {peak:.0f} MB"
        )


def embed() -> None:
    from app.indexing.embed import ImageEmbedder

    OUT.mkdir(parents=True, exist_ok=True)
    store = OUT / "siglip.npz"
    known = dict(np.load(store)) if store.exists() else {}
    model, times = ImageEmbedder(), []
    for entry in pictures():
        if entry["file"] in known:
            continue
        image = load(entry)
        start = time.perf_counter()
        known[entry["file"]] = model(image)
        times.append(time.perf_counter() - start)
    np.savez(store, **known)
    report("picture vectors", times)


def search() -> None:
    from app.indexing.embed import TextEmbedder

    known = dict(np.load(OUT / "siglip.npz"))
    entries = [e for e in pictures() if e["file"] in known]
    matrix = np.stack([known[e["file"]] for e in entries])
    model, times, hits = TextEmbedder(), [], []
    for group, sentence in QUERIES.items():
        relevant = np.array([group in e["groups"] for e in entries])
        if not relevant.any():
            print(f"  {group}: no pictures")
            continue
        start = time.perf_counter()
        scores = matrix @ model(sentence)
        times.append(time.perf_counter() - start)
        top = np.argsort(-scores)[:5]
        hits.append(relevant[top].any())
        print(f"  {sentence!r}: {relevant[top].sum()}/5 from its group, best {scores[top[0]]:.3f}")
    print(f"correct picture in top 5: {np.mean(hits):.0%} of {len(hits)} queries")
    report("search", times)


def faces() -> None:
    from app.indexing.faces import FaceReader

    model, times, vectors, owners = FaceReader(), [], [], []
    for entry in pictures():
        if not any(g.startswith("crew-") for g in entry["groups"]):
            continue
        image = np.asarray(load(entry))
        start = time.perf_counter()
        found = model(image)
        times.append(time.perf_counter() - start)
        for face in found:
            vectors.append(face.vector)
            owners.append(entry["file"])
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez(OUT / "faces.npz", vectors=np.array(vectors), files=np.array(owners))
    print(f"{len(vectors)} faces in {len(set(owners))} pictures")
    report("faces", times)


def pets() -> None:
    from app.indexing.pets import PetFinder

    model, times = PetFinder(), []
    right = {"cat": [0, 0], "dog": [0, 0]}
    false = other = 0
    for entry in pictures():
        kinds = {g.split("-")[0] for g in entry["groups"]} & {"cat", "dog"}
        people = any(g.startswith("crew-") for g in entry["groups"])
        if people:
            continue
        image = np.asarray(load(entry))
        start = time.perf_counter()
        found = {p.kind for p in model(image)}
        times.append(time.perf_counter() - start)
        for kind in kinds:
            right[kind][0] += kind in found
            right[kind][1] += 1
        if not kinds:
            other += 1
            false += bool(found)
    print(f"found (hits, pictures): {right}; pets reported in {false} of {other} other pictures")
    report("pets", times)


if __name__ == "__main__":
    steps = {"embed": embed, "search": search, "faces": faces, "pets": pets}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]]()
