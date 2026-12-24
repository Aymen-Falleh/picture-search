#!/usr/bin/env bash
# Index real pictures, kill the server without warning midway, restart, and look for damage.
# Usage: eval/crash_check.sh [number of pictures]   (needs testset/images and data/models)
set -euo pipefail
cd "$(dirname "$0")/.."
count=${1:-90} port=8017 work=$(mktemp -d)
trap 'kill "${pid:-}" 2>/dev/null || true; rm -rf "$work"' EXIT
mkdir -p "$work/data" "$work/photos"
ln -s "$PWD/../data/models" "$work/data/models"
find "$PWD/../testset/images" -type f -name '*.jpg' | sort | head -n "$count" | xargs -I{} cp {} "$work/photos/"
[ "$(ls "$work/photos" | wc -l)" = "$count" ] || { echo "not enough test pictures"; exit 1; }
export DATA_DIR=$work/data PHOTOS_DIR=$work/photos STATIC_DIR=$work/none

status() { curl -fs -m 5 "localhost:$port/api/index"; }
start() {
  .venv/bin/python -m uvicorn app.main:app --port $port --log-level warning &
  pid=$!
  for _ in $(seq 60); do status >/dev/null 2>&1 && break; sleep 0.25; done
  curl -fs -X POST "localhost:$port/api/index/start" >/dev/null
}
wait_for() { for _ in $(seq 400); do status | jq -e "$1" >/dev/null && return; sleep 0.25; done; status; exit 1; }

start
wait_for ".stage == \"embed\" and .done >= $((count / 3))"
kill -9 $pid; wait $pid 2>/dev/null || true
echo "killed; saved so far: $(.venv/bin/python -c "import sqlite3; print(sqlite3.connect('$work/data/app.db').execute('SELECT stage, count(*) FROM stages GROUP BY stage').fetchall())")"
start
wait_for '.state != "running"'
status; echo
grep VmHWM "/proc/$pid/status"
.venv/bin/python - "$work/data" "$count" <<'PY'
import sqlite3, sys
from pathlib import Path
data, count = Path(sys.argv[1]), int(sys.argv[2])
one = lambda q: sqlite3.connect(data / "app.db").execute(q).fetchone()
assert one("SELECT count(*), count(DISTINCT path) FROM photos") == (count, count)
assert one("SELECT count(*) FROM stages WHERE error IS NULL") == (count * 2,)
assert one("SELECT count(*) FROM embeddings") == (count,)
assert len(list((data / "copies").iterdir())) == count * 2
print("OK: every picture indexed exactly once")
PY
