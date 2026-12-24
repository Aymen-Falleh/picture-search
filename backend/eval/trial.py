"""Model trial: accuracy, speed and memory of each local model on the test pictures.

    uv run python -m eval.trial embed|search|faces|people|pets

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
    """Checked answers: does a right picture come up, and do absent things score lower?"""
    from app.indexing.embed import TextEmbedder

    queries = json.loads((ROOT / "testset" / "queries.json").read_text())
    known = dict(np.load(OUT / "siglip.npz"))
    files = np.array([e["file"] for e in pictures() if e["file"] in known])
    matrix = np.stack([known[f] for f in files])
    model, times, ranks, best = TextEmbedder(), [], [], []
    for sentence, right in queries["present"].items():
        start = time.perf_counter()
        scores = matrix @ model(sentence)
        times.append(time.perf_counter() - start)
        order = np.argsort(-scores)
        ranks.append(int(np.flatnonzero(np.isin(files[order], right))[0]) + 1)
        best.append(float(scores.max()))
        if ranks[-1] > 1:
            top = [files[i] for i in order[:3]]
            print(f"  {sentence!r}: first right answer at {ranks[-1]}, top {top}")
    absent = {s: float((matrix @ model(s)).max()) for s in queries["absent"]}
    print(
        f"{len(files)} pictures, {len(ranks)} descriptions: right first "
        f"{np.mean(np.array(ranks) == 1):.0%}, right in top 5 {np.mean(np.array(ranks) <= 5):.0%}"
    )
    print("lowest scores for things in the set:", np.round(sorted(best)[:4], 3))
    print(
        "highest for things that are not:",
        sorted(((round(v, 3), k) for k, v in absent.items()))[-4:],
    )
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


def people() -> None:
    """Three portraits per person, then find that person in the crew pictures."""
    from app.indexing.faces import FaceReader

    truth = json.loads((ROOT / "testset" / "people.json").read_text())["pictures"]
    stored = np.load(OUT / "faces.npz")
    reader = FaceReader()
    portraits: dict[str, list[np.ndarray]] = {}
    for entry in pictures():
        for group in entry["groups"]:
            if group.startswith("portrait-"):
                found = reader(np.asarray(load(entry)))
                if found:
                    biggest = max(found, key=lambda f: f.box[2] * f.box[3])
                    portraits.setdefault(group.split("-")[1], []).append(biggest.vector)
    seen = set(stored["files"])
    used = {e["file"] for e in pictures() if any(g.startswith("portrait") for g in e["groups"])}
    files = [f for f in truth if f in seen and f not in used]
    for cut in (0.25, 0.3, 0.363, 0.4, 0.45, 0.5):
        right = returned = expected = 0
        for person, vectors in portraits.items():
            refs = np.stack(vectors[:3])
            for file in files:
                hit = (stored["vectors"][stored["files"] == file] @ refs.T).max() >= cut
                real = any(n.split()[-1].lower() == person for n in truth[file])
                right += hit and real
                returned += hit
                expected += real
        print(
            f"cut {cut}: {right}/{returned} returned are correct ({right / returned:.0%}), "
            f"{right}/{expected} found ({right / expected:.0%})"
        )


def pets() -> None:
    from app.indexing.pets import PetFinder

    model, times = PetFinder(), []
    right = {"cat": [0, 0], "dog": [0, 0]}
    false = other = 0
    for entry in pictures():
        kinds = {g.split("-")[0].rstrip("s") for g in entry["groups"] if g != "dog-beach"}
        kinds &= {"cat", "dog"}
        skip = any(g.startswith(("crew-", "portrait-", "dog-beach")) for g in entry["groups"])
        if skip:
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
    steps = {"embed": embed, "search": search, "faces": faces, "people": people, "pets": pets}
    if len(sys.argv) != 2 or sys.argv[1] not in steps:
        sys.exit(__doc__)
    steps[sys.argv[1]]()
