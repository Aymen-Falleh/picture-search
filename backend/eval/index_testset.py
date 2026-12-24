"""Indexes the test pictures into data/test with the app's own indexer. Safe to stop and rerun."""

import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def use_test_library() -> None:
    os.environ["DATA_DIR"] = str(ROOT / "data" / "test")
    os.environ["PHOTOS_DIR"] = str(ROOT / "testset" / "images")


def main() -> None:
    use_test_library()
    from app.db import init_db
    from app.indexing.stages import build_indexer

    init_db()
    indexer, seen = build_indexer(), {}
    start = time.perf_counter()
    worker = threading.Thread(target=indexer.run)
    worker.start()
    while worker.is_alive():
        p = indexer.progress
        seen.setdefault(p.stage or "scan", time.perf_counter() - start)
        time.sleep(0.2)
    peak = Path("/proc/self/status").read_text().split("VmHWM:")[1].split("\n")[0].strip()
    print({k: round(v, 1) for k, v in seen.items()}, f"end {time.perf_counter() - start:.0f}s")
    print(indexer.progress, "peak memory", peak)


if __name__ == "__main__":
    main()
