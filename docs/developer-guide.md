# Developer guide

For coming back after a break. [How it works](architecture.md) explains the ideas and has the diagrams;
this page is about running and changing the code.

## Where things stand
Version 1.0 is complete: every planned feature is built, and nothing is half-finished.

| Open point | Detail |
|---|---|
| Finds 63% of a person's pictures; the goal was 85% | Small, turned and covered faces are missed. A better free face model is the most promising next step |
| Finds 35 to 55% of a pet's pictures from 3 examples | Look-alike animals; more examples help |
| Tested on 287 openly licensed pictures | Not yet measured on a private library |
| Ideas left out on purpose | Search by date (dates are already stored), other languages, captions for very specific questions |

## Run it for development
Needs Python 3.11 with [uv](https://docs.astral.sh/uv/), and Node 22.

```bash
# terminal 1: the server on port 8000, using ./photos and ./data
cd backend && uv sync && uv run uvicorn app.main:app --port 8000

# terminal 2: the page, which reloads as you edit; it passes /api on to port 8000
cd frontend && npm ci && npm run dev
```

Stop the Docker version first: it uses the same port and the same `data/`.
`PHOTOS_DIR` and `DATA_DIR` choose other folders.

## Find your way

| I want to change… | Look in |
|---|---|
| Which names and words are understood | `backend/app/search/parser.py` |
| What counts as a match | `backend/app/search/rank.py` |
| How a search is put together | `backend/app/search/service.py` |
| Printed-word search | `backend/app/search/words.py` |
| How sure the app must be to name someone | `LIMITS` in `backend/app/people.py` |
| Finding faces, animals, text | `backend/app/indexing/faces.py`, `pets.py`, `ocr.py` |
| The order of the stages | `STAGES` in `backend/app/indexing/stages.py` |
| Stop, resume and failures | `backend/app/indexing/pipeline.py` |
| New, moved and missing files | `backend/app/indexing/scan.py` |
| Model downloads | `backend/app/model_files.py` |
| Tables | `backend/app/db.py` |
| Server addresses | `backend/app/api/` |
| Server calls made by the page | `frontend/src/lib/api.ts` |
| The 3D stage | `frontend/src/space/scene.ts` (positions), `Stage.tsx` (drawing) |
| Colors, type, spacing | `frontend/src/index.css`, explained in [DESIGN.md](../DESIGN.md) |

## Common changes

**Improve a stage.** Edit it, then raise its version number in `STAGES`. The next Start redoes only that
stage. Names, "not them" and dismissals are kept as long as the model stays the same.

**Add a stage.** Write a `load_…` function in `stages.py` that loads the model and returns `work(photo)`,
which returns a function that saves. Add it to `STAGES`, add its table to `db.py`, and its label to
`frontend/src/library/Library.tsx`.

**Replace a model.** Vectors from two models cannot be compared, so this needs more care:
1. Add the file and its SHA-256 to `model_files.py`.
2. Raise the version of every stage that uses it. SigLIP is used by both `embed` and `pets`.
3. Names rest on old vectors: expect to delete the affected people or pets and name them again.
4. Measure the limits again: `rank.py` for SigLIP, `LIMITS` in `people.py` for faces and pets.
5. If the vector length changes, update the 768 in `search/library.py`.

**Add a column.** `CREATE TABLE IF NOT EXISTS` does not change an existing library. Add an `ALTER TABLE`
in `init_db`, like the ones already there.

## Check it

| Check | Command | Needs |
|---|---|---|
| Backend tests | `cd backend && uv run pytest` | nothing; models are faked |
| Style | `cd backend && uv run ruff check . && uv run ruff format --check .` | nothing |
| Types and build | `cd frontend && npm run build` | nothing |
| Search quality | `cd backend && uv run python -m eval.run_text` | test library |
| People quality | `cd backend && uv run python -m eval.run_people` | test library |
| Kill and resume, offline | `backend/eval/docker_check.sh` | test pictures, models, `docker compose build` |
| Whole journey in Chrome | `cd frontend && node e2e/journey.mjs http://127.0.0.1:8020/` | test server with three names |
| Accessibility | `cd frontend && node e2e/access.mjs http://127.0.0.1:8020/` | test server with two names |

After changing anything about search or faces, run the quality checks and update
[search quality](search-quality.md).

**The test library** is separate from your own pictures:

```bash
python testset/collect.py fetch                     # download the pictures, credited in the manifest
cd frontend && npm run build && cd ../backend
uv run python -m eval.index_testset                 # read them into data/test
DATA_DIR=../data/test PHOTOS_DIR=../testset/images \
  uv run uvicorn app.main:app --port 8020           # the test server
```

## Publish a change
Make a branch, open a pull request, and merge when the three checks pass (backend, frontend, Docker build).
Pictures, face data, models and `.env` are ignored by git and must stay out of it.

## When something is wrong

| Symptom | Likely cause |
|---|---|
| "Photos folder not found" | `PHOTOS_DIR` in `.env` is wrong. Run `docker compose up -d` after correcting it |
| Permission error in `data/` | It belongs to another user. Set `APP_UID` and `APP_GID` in `.env` (`id -u`, `id -g`) |
| First Start fails at once | The models could not be downloaded. Choose Start again; downloads continue where they stopped |
| Port already in use | Set another `PORT` in `.env` |
| Only the grid is shown | Reduced motion, a small window, or no WebGL. Otherwise choose **Show space** |
| Anything else | `docker compose logs` |

## Other documents
- [Search quality](search-quality.md): what was measured, and known mistakes
- [Model trial](model-trial.md): why these models
- [Project brief](../PROJECT-BRIEF.md), [product](../PRODUCT.md), [design](../DESIGN.md): what was asked for, and the look
- [Demo video](../demo/README.md): how to record it again
