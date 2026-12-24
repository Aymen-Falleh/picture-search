"""Scores search with printed words, and checks they do not disturb ordinary descriptions.

Needs `eval.index_testset` first.
"""

import json

from eval.index_testset import ROOT, use_test_library
from eval.run_search import score


def main() -> None:
    use_test_library()
    from app.db import connect, init_db
    from app.search import words
    from app.search.service import SearchService

    init_db()
    queries = json.loads((ROOT / "testset" / "queries.json").read_text())
    with connect() as db:
        path = {r["id"]: r["path"] for r in db.execute("SELECT id, path FROM photos")}
    service = SearchService()
    first = shown = 0
    for sentence, right in queries["text_present"].items():
        names = [path[r["id"]] for r in service.search(sentence)["results"]]
        first += names[:1] == right
        shown += right[0] in names[:5]
        if right[0] not in names[:5]:
            print(f"  missed: {sentence}", names[:3])
    total = len(queries["text_present"])
    wrong = [s for s in queries["text_absent"] if service.search(s)["results"]]
    print(f"== printed words: first {first}/{total}, top 5 {shown}/{total}")
    print(f"absent words refused: {len(queries['text_absent']) - len(wrong)}", wrong or "")

    groups = {
        e["file"]: e["groups"] for e in json.loads((ROOT / "testset" / "manifest.json").read_text())
    }
    shown = right = seen = 0
    for sentence, group in queries["short_present"].items():
        top = [path[r["id"]] for r in service.search(sentence)["results"]][:5]
        shown += bool(top)
        seen += len(top)
        right += sum(any(g.startswith(group) for g in groups[f]) for f in top)
        if not top:
            print(f"  refused: {sentence}")
    wrong = [s for s in queries["short_absent"] if service.search(s)["results"]]
    print(f"== one or two words: answered {shown}/{len(queries['short_present'])}, ", end="")
    print(f"first five right {right / max(seen, 1):.0%}, absent refused ", end="")
    print(f"{len(queries['short_absent']) - len(wrong)}/{len(queries['short_absent'])}", wrong)

    files = Files(path)
    find = words.find
    for label, reader in (("with printed words", find), ("without", lambda *_: {})):
        words.find = reader
        for prefix in ("", "later_", "fresh_"):
            present = queries[prefix + "present"]
            absent = queries.get(prefix + "absent") or queries["later_absent"]
            score(service, files, f"{label}, {prefix or 'tuning'}", present, absent)


class Files(dict):
    """Photo numbers to file names, the way the description scorer looks them up."""


if __name__ == "__main__":
    main()
