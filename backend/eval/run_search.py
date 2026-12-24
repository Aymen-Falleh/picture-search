"""Scores the real search code on the test pictures. Needs `eval.trial embed` first."""

import json

import numpy as np

from app.search.library import Vectors
from app.search.service import SearchService
from eval.trial import OUT, ROOT, pictures


class Fixed:
    def __init__(self, vectors: Vectors):
        self._vectors = vectors

    def vectors(self) -> Vectors:
        return self._vectors


def main() -> None:
    queries = json.loads((ROOT / "testset" / "queries.json").read_text())
    known = dict(np.load(OUT / "siglip.npz"))
    files = [e["file"] for e in pictures() if e["file"] in known]
    service = SearchService()
    service.library = Fixed(Vectors(np.arange(len(files)), np.stack([known[f] for f in files])))

    print(f"{len(files)} pictures")
    for label, prefix in (("used while tuning", ""), ("written after tuning", "later_")):
        score(service, files, label, queries[prefix + "present"], queries[prefix + "absent"])


def score(service, files, label, present, absent) -> None:
    top5, precision, recall, times = [], [], [], []
    for sentence, right in present.items():
        found = service.search(sentence)
        times.append(found["ms"])
        names = [files[r["id"]] for r in found["results"]]
        strong = [files[r["id"]] for r in found["results"] if r["strong"]]
        top5.append(any(n in right for n in names[:5]))
        precision.append(np.mean([n in right for n in strong]) if strong else 0)
        recall.append(np.mean([n in names for n in right]))
        if not top5[-1] or precision[-1] < 0.5:
            print(f"  weak: {sentence!r} strong {len(strong)}, correct {precision[-1]:.0%}")
    shown = [s for s in absent if service.search(s)["results"]]
    print(f"== {label}: {len(present)} descriptions, {len(absent)} absent things")
    print(f"right picture in top 5: {np.mean(top5):.0%}")
    print(f"strong results correct: {np.mean(precision):.0%}")
    print(f"right pictures shown: {np.mean(recall):.0%}")
    print(f"absent things refused: {1 - len(shown) / len(absent):.0%}", shown or "")
    print(f"median time {np.median(times):.0f} ms")


if __name__ == "__main__":
    main()
