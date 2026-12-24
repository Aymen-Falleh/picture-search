#!/usr/bin/env bash
# Kills the real container midway through indexing, restarts it, and checks nothing is lost.
# The container has no network at all, which proves the app works offline once models are present.
# Usage: eval/docker_check.sh [number of pictures]   (needs the built image and testset/images)
set -euo pipefail
cd "$(dirname "$0")/../.."
count=${1:-40} name=picture-search-check work=$(mktemp -d)
trap 'docker rm -f $name >/dev/null 2>&1 || true; rm -rf "$work"' EXIT
mkdir -p "$work/data/models" "$work/photos"
find testset/images -type f -name '*.jpg' | sort | head -n "$count" | xargs -I{} cp {} "$work/photos/"
[ "$(ls "$work/photos" | wc -l)" = "$count" ] || { echo "not enough test pictures"; exit 1; }

docker run -d --name $name --network none --memory 1536m --cap-drop ALL \
  --security-opt no-new-privileges:true --user "$(id -u):$(id -g)" \
  -v "$work/photos:/photos:ro" -v "$work/data:/data" -v "$PWD/data/models:/data/models:ro" \
  rag_for_pictures-app >/dev/null

inside() { docker exec -i $name python -; }
start() {
  inside <<'PY'
import time, urllib.request as u
for _ in range(80):
    try: u.urlopen("http://127.0.0.1:8000/api/health", timeout=2); break
    except OSError: time.sleep(0.25)
u.urlopen(u.Request("http://127.0.0.1:8000/api/index/start", method="POST"))
PY
}
wait_until() {
  inside <<PY
import json, time, urllib.request as u
for _ in range(600):
    s = json.load(u.urlopen("http://127.0.0.1:8000/api/index"))
    if $1: print(s); break
    time.sleep(0.2)
else: raise SystemExit(f"timed out: {s}")
PY
}

start
wait_until "s['stage'] == 'faces' and s['done'] >= $((count / 2))"
docker kill $name >/dev/null && echo "container killed"
docker start $name >/dev/null
start
wait_until "s['state'] != 'running'"
inside <<PY
import json, sqlite3, urllib.request as u
from pathlib import Path
one = lambda q: sqlite3.connect("/data/app.db").execute(q).fetchone()
assert one("SELECT count(*), count(DISTINCT path) FROM photos") == ($count, $count)
stages = one("SELECT count(*), count(DISTINCT stage), sum(error IS NOT NULL) FROM stages")
assert stages == ($count * stages[1], stages[1], 0), stages
assert one("SELECT count(*) FROM embeddings") == ($count,)
assert one("SELECT count(*) - count(DISTINCT photo_id || kind || x || y || w) FROM sightings") == (0,)
r = u.Request("http://127.0.0.1:8000/api/search", json.dumps({"text": "a cat"}).encode(), {"Content-Type": "application/json"})
found = json.load(u.urlopen(r)); print("search offline:", len(found["results"]), "results,", len(found["closest"]), "closest,", found["ms"], "ms")
peak = Path("/sys/fs/cgroup/memory.peak"); print("peak container memory since restart (MB, includes file cache):", int(peak.read_text()) >> 20 if peak.exists() else "unknown")
print("OK: every picture indexed exactly once, without a network")
PY
