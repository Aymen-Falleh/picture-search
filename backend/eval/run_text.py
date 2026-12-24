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
