# How it works

```
Browser: React, 3D stage (three.js)
   │  http://127.0.0.1:8000, this computer only
┌──▼───────────────── one Docker container ─────────────────┐
│ FastAPI: API, built frontend, live progress               │
│   Search   names → people filter                          │
│            words → picture similarity + printed text      │
│   Indexer  copies → meaning → faces → pets → printed text │
└──┬─────────────────────────┬──────────────────────────────┘
   your pictures             data/
   (read-only)               SQLite, small copies, models
```

## Indexing
- Each step runs over the whole library before the next one starts, so only one model is in memory at a time.
- Every finished picture is saved in one transaction. After a stop, only the picture in progress is redone.
- Pictures are recognized by a hash of their content, so moving or renaming a file does not index it again.
- A broken file is listed in the Library screen and never blocks the others. It is tried again at the next start; a picture that stops the whole app twice is left out.

## Searching
1. Known names and their other words ("me") are taken out of the sentence. They filter the pictures: *together*, *any* or *only*.
2. The remaining words become a vector, which is compared with every picture. 2,000 vectors take about 6 MB, so an exact comparison is instant and needs no vector database.
3. The same words are looked up in the text read from the pictures. Words in quotes must be printed in the picture.
4. A picture counts as a match only if it fits the words well enough, judged by its similarity and by how far it stands out from the library. If none does, the app says so and shows the closest ones separately.

## People and pets
- A face becomes 128 or more numbers. Two pictures of the same person give similar numbers.
- Naming a group or adding an example gives the app references. It then names similar faces by itself.
- What you confirm or refuse always wins over what the app works out.
- Unnamed faces are only grouped. The app has no list of people and never tries to find out who a stranger is.
- Cats and dogs work the same way, using the picture inside the animal's outline rather than the room around it.

## The stage
- Similar pictures are placed next to each other when the library changes.
- Shared thumbnail sheets draw the whole library in a few steps; only the largest pictures on screen load a sharper copy.
- Drawing stops when nothing moves. If frames become slow, the resolution drops by itself.
- The grid does everything the stage does. It is used with reduced motion, on phones, and without WebGL.

## Privacy
- The pictures folder is mounted read-only and the port is open to this computer only.
- The internet is used once, to download the models. Each file is checked against a known fingerprint.
- Requests coming from other websites open in the browser are refused.
- Words you search for are kept out of the page address, because browsers can sync their history online.
- An example picture used in a search is not saved. For a person or pet, only its numbers are kept.
- Forgetting a person removes the name, the examples and the matches.
- Data of pictures you deleted is kept until you choose "Forget them" in the Library.

## What would change with a larger library
| Size | Change |
|---|---|
| Above about 10,000 pictures | Load pictures in the grid page by page |
| Above about 100,000 pictures | Replace the exact comparison with a vector index |
| Other languages | Use SigLIP 2: about 170 MB more, and the library is indexed again |
