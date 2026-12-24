# Picture search

Find your own pictures by describing them, naming who is in them, showing a similar one, or typing words printed in them.

It runs entirely on your computer. No account, no fees, and no picture ever leaves it.

![Dragging one person onto another shows the pictures with both of them](demo/picture-search/together.gif)

[Watch the demo](demo/picture-search/picture-search.mp4) (68 seconds, no sound) · [Picture credits](demo/CREDITS.md)

- **Describe:** "a cat on a sofa"
- **Name:** "me and Sam at the beach", then switch between *all of them*, *any of them* and *only them*
- **Show:** drop in a picture to find similar ones
- **Read:** "population of Qatar" finds the chart that says so; use quotes for exact words

## Start
You need Docker and about 2 GB of free memory.

```bash
cp .env.example .env      # set PHOTOS_DIR to your pictures folder
mkdir -p -m 700 data
docker compose up -d --build
```

Open http://127.0.0.1:8000, go to **Library** and choose **Start**. The first start downloads the models. You can search while the work goes on, and stop at any time: it continues where it left off.

Then open **People & pets**, name the groups you recognize, and add "me" as another word for yourself.

## Good to know
- Your pictures folder is read-only for the app. Everything it creates is in `data/`; delete that folder to start over.
- `data/` holds small copies of your pictures and descriptions of faces. Treat it as privately as the pictures.
- A picture you delete from the folder disappears from the app. Its small copies, faces and words are kept until you choose **Forget them** in the Library, in case the drive was only unplugged.
- Broken, unreadable or extremely large pictures are listed in the Library and never stop the others.
- Searches are in English.
- Two very similar pets can be confused. Open the picture and choose "Not …" to correct it.
- It finds what can be seen, not what you remember about the moment ("the third time we ate pizza").

## Quality
Measured on 287 openly licensed test pictures, not on your own:

| | |
|---|---|
| Right picture in the top 5 for a description | 97% of 36 fresh descriptions |
| "No good match" when it is not there | 83% of 12 fresh questions |
| Pictures shown for a person that really show that person | 95% |
| A person's pictures that are found | **63%**; the goal was 85%. Small, turned and covered faces are missed |
| Search time | about 90 ms by words, 0.6 s by picture |

More in [search quality](docs/search-quality.md) and [model trial](docs/model-trial.md).

## Development
```bash
cd backend && uv sync && uv run uvicorn app.main:app --port 8000
cd frontend && npm ci && npm run dev
```

| Check | Command |
|---|---|
| Backend tests | `cd backend && uv run pytest` |
| Test pictures | `python testset/collect.py fetch` |
| Search quality | `cd backend && uv run python -m eval.run_text` |
| Stop and resume, offline | `backend/eval/docker_check.sh` |
| Whole journey in Chrome | `cd frontend && node e2e/journey.mjs` |
| Accessibility scan | `cd frontend && node e2e/access.mjs` |

[How it works](docs/architecture.md)
