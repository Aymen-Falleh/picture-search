# How it works

Read this first when you come back to the project. To run or change the code, continue with the
[developer guide](developer-guide.md).

**The idea in three sentences.** The app reads every picture once and turns what it sees into numbers,
names and words. A search turns your question into the same kind of numbers and compares. No text is
ever generated, so this is a search engine, not a RAG chatbot.

1. [The parts](#1-the-parts)
2. [Reading the library](#2-reading-the-library)
3. [Searching](#3-searching)
4. [Recognizing people and pets](#4-recognizing-people-and-pets)
5. [What is stored](#5-what-is-stored)
6. [The interface](#6-the-interface)
7. [Privacy](#7-privacy)
8. [Why it is built this way](#8-why-it-is-built-this-way)

## Words used here

| Word | Meaning |
|---|---|
| Vector | A list of numbers describing a picture, a sentence or a face. Alike things get alike vectors |
| Similarity | How alike two vectors are. 1 is identical |
| Stage | One step of reading the library, such as finding faces |
| Sighting | One face or one animal in one picture |
| Subject | A person or pet you named |
| Example | A vector learned from a picture you gave to show what a subject looks like |
| Copy | A smaller version of a picture (512 or 1600 pixels), made by the app |

## 1. The parts

```mermaid
flowchart TB
    subgraph browser["Browser"]
        ui["React page<br/>3D stage or flat grid"]
    end
    subgraph container["One Docker container, 127.0.0.1:8000"]
        api["FastAPI<br/>API and built page"]
        search["Search<br/>answers questions"]
        indexer["Indexer<br/>one background thread"]
        models["Models on the CPU<br/>SigLIP, YuNet, SFace, YOLOX, RapidOCR"]
    end
    photos[("Your pictures<br/>read-only")]
    data[("data/<br/>app.db, copies, sheets, models")]

    ui -- "search, name, start" --> api
    api -- "results, live progress" --> ui
    api --> search
    api --> indexer
    search --> models
    indexer --> models
    photos --> indexer
    indexer --> data
    data --> search
```

There is no separate database server, queue or model server. Everything the app creates is in `data/`.

## 2. Reading the library

Choosing **Start** in the Library runs this once over the folder. Each stage goes through all the
pictures before the next begins, so stages never pile up in memory.

```mermaid
flowchart TD
    start(["Start"]) --> scan["Look through the folder<br/>new, changed, moved, missing"]
    scan --> copies["copies<br/>two smaller copies, size, date"]
    copies --> embed["embed<br/>SigLIP: picture to vector"]
    embed --> faces["faces<br/>YuNet finds, SFace describes"]
    faces --> pets["pets<br/>YOLOX finds, SigLIP describes the crop"]
    pets --> text["text<br/>RapidOCR reads printed words"]
    text --> names["Recompute automatic names"]
    names --> done(["Ready"])
    embed -. "pictures can be searched<br/>from here on" .-> searchable(["Search"])
```

| Rule | How |
|---|---|
| A file is read again only if it changed | Size and date are checked first, then a SHA-256 of the content |
| Moving or renaming a picture costs nothing | A missing file and a new one with the same hash are the same picture |
| Improving one stage does not redo the others | Each stage has a version number; raising it redoes only that stage |
| An unplugged drive loses nothing | Missing pictures are hidden, and deleted only with **Forget them** |

### Stopping, crashing and broken files

The result and its "done" mark are saved in one transaction. A picture is also marked *before* the
work, so a picture that brings down the whole app is noticed.

```mermaid
stateDiagram-v2
    state "Waiting" as waiting
    state "Being read" as reading
    state "Done" as done
    state "Failed, listed in the Library" as failed
    state "Interrupted" as stopped
    state "Left out" as out

    [*] --> waiting
    waiting --> reading
    reading --> done: saved
    reading --> failed: file cannot be read
    failed --> waiting: next Start
    reading --> stopped: the app died
    stopped --> reading: next Start, after all the others
    stopped --> out: the app died on it again
    done --> waiting: file changed or stage version raised
```

**Pause** finishes the picture in progress first, so it never causes an interruption.

## 3. Searching

Example: **"me and Sam at the beach"**.

```mermaid
flowchart TD
    q["me and Sam at the beach"] --> parse{"Known names<br/>in the sentence?"}
    parse -- "me, Sam" --> filter["Keep pictures with both<br/>together, any or only"]
    parse -- "no names" --> all["Keep all pictures"]
    parse -- "at the beach" --> vector["SigLIP: words to vector"]
    parse -- "at the beach" --> printed["Look the words up in<br/>text read from pictures"]
    vector --> compare["Compare with every picture"]
    compare --> score["Score = similarity<br/>minus 0.35 × library median"]
    filter --> keep["Only the kept pictures"]
    all --> keep
    score --> keep
    keep --> good["Drop those that fit too poorly,<br/>which can be all of them"]
    good --> join["Add kept pictures whose<br/>printed words match"]
    printed --> join
    join --> any{"Anything found?"}
    any -- yes --> results["Strong matches first,<br/>then might also fit"]
    any -- no --> none["No good match,<br/>closest pictures offered separately"]
```

- **Why words can find pictures:** SigLIP was trained so that a picture and a sentence describing it get
  alike vectors. Nobody has to tag anything.
- **Why the median is subtracted:** raw similarity alone cannot tell "a violin" with only guitars in the
  library from a real, weak match. The floor and the 0.35 were measured, see
  [search quality](search-quality.md).
- **Only names, no other words:** every picture with those people is returned, newest first.
- **"my cat"** means any cat you named. **"show me"** is not read as the person called "me".
- **Quoted words** must be printed in the picture.

The other two ways to search use the same comparison:

| Search | Vector compared with the library | Saved? |
|---|---|---|
| Drop in a picture | That picture's vector, optionally blended with words | No |
| "Find similar" on an opened picture | The vector already stored for it | Already there |

### One request from start to end

```mermaid
sequenceDiagram
    participant P as Page
    participant A as api/search.py
    participant S as search/service.py
    participant D as app.db
    P->>A: POST /api/search
    A->>S: ask(sentence, subjects, mode)
    S->>D: names and other words
    S->>S: parser.py splits names from words
    S->>D: pictures with those people
    S->>D: printed words
    S->>S: SigLIP vector, compare in memory, rank.py
    S-->>P: results, closest, people understood
    P->>P: light the matches, move them forward
```

The people understood are shown as switched-on names, so a wrong reading can be seen and corrected.

## 4. Recognizing people and pets

```mermaid
flowchart TD
    seen["Unnamed faces and animals"] --> group["Alike ones are grouped"]
    group --> you["You name a group,<br/>or add an example picture"]
    you --> refs["References:<br/>confirmed sightings and examples"]
    refs --> sure["Very alike sightings<br/>become extra references"]
    sure --> match{"Alike enough<br/>to a reference?"}
    match -- yes --> named["Named by the app"]
    match -- no --> seen
    named --> check{"Right?"}
    check -- "you confirm" --> refs
    check -- "Not them" --> refused["Remembered:<br/>not them"]
    refused --> seen
```

- All automatic names are recomputed after every change; it is quick and avoids old mistakes lingering.
- What you confirm or refuse always wins over what the app works out.
- A person can appear only once in a picture, so only the best face gets the name.
- Pets are compared by the crop around the animal, not the room, and need a much higher similarity.
- Unnamed faces are only grouped. The app has no list of people and never tries to identify a stranger.

| | Recognized from | Extra reference from | Grouped from |
|---|---|---|---|
| Person | 0.42 | 0.60 | 0.45 |
| Cat or dog | 0.88 | 0.92 | 0.90 |

## 5. What is stored

One SQLite file, `data/app.db`. The tables are defined in `backend/app/db.py`.

```mermaid
erDiagram
    photos ||--o{ stages : "progress of"
    photos ||--o| embeddings : "described by"
    photos ||--o| ocr : "printed words"
    photos ||--o{ sightings : "shows"
    subjects |o--o{ sightings : "named in"
    subjects ||--o{ aliases : "also called"
    subjects ||--o{ examples : "learned from"
    subjects ||--o{ rejections : "is not"
    sightings ||--o{ rejections : "refused for"

    photos {
        int id
        text path "relative to the folder"
        text hash "SHA-256 of the file"
        text taken_at
        int missing
    }
    stages {
        text stage
        int version
        text error "empty when it worked"
    }
    embeddings {
        blob vector "768 numbers"
    }
    ocr {
        text text "full-text index"
    }
    sightings {
        text kind "person, cat or dog"
        real box "x, y, w, h as fractions"
        blob vector
        int confirmed "said by you"
        int dismissed "nobody is here"
    }
    subjects {
        text name
        text kind
        int color
    }
```

| In `data/` | Can it be deleted? |
|---|---|
| `app.db` | Loses all names and corrections. **This is the file to back up**, with the app stopped |
| `copies/` | Not on its own: the pictures would stay blank. Delete it only together with `app.db` |
| `sheets/` | Yes, made again when needed |
| `models/` | Yes, downloaded again (about 270 MB) |

## 6. The interface

```mermaid
flowchart LR
    route["lib/route.ts<br/>where you are, what you asked"] --> app["App.tsx<br/>asks the server"]
    app --> choice{"3D possible<br/>and wanted?"}
    choice -- yes --> stage["space/Stage.tsx<br/>draws with three.js"]
    choice -- no --> grid["search/Pictures.tsx<br/>flat grid"]
    scene["space/scene.ts<br/>positions and light"] --> stage
    app --> dock["search/SearchDock.tsx<br/>search field and names"]
    app --> photo["photo/PhotoView.tsx<br/>one picture, large"]
    dock -- "new question" --> route
    stage -- "open" --> route
    grid -- "open" --> route
```

- The browser's history is the source of truth, so Back, Forward and reload work.
- The server places similar pictures next to each other (`backend/app/space.py`); the page adds depth.
- Shared thumbnail sheets draw the whole library in a few steps; only the largest pictures on screen
  load a sharper copy.
- Drawing stops when nothing moves. If frames become slow, the resolution drops by itself.
- The grid does everything the stage does. It is used with reduced motion, on phones, and without WebGL.
- Live progress comes through one open connection (`/api/index/events`).

The look and its reasons are in [DESIGN.md](../DESIGN.md).

## 7. Privacy

- The pictures folder is mounted read-only and the port is open to this computer only.
- The internet is used only to download the models, once. Each file is checked against a known fingerprint.
- Requests coming from other websites open in the browser are refused.
- Words you search for are kept out of the page address, because browsers can sync their history online.
- An example picture used in a search is not saved. For a person or pet, only its numbers are kept.
- Forgetting a person removes the name, the examples and the matches.
- Data of pictures you deleted is kept until you choose **Forget them** in the Library.

## 8. Why it is built this way

| Choice | Reason |
|---|---|
| No vector database | 2,000 vectors take about 6 MB, so comparing with all of them is instant |
| No language model | A useful one does not fit in 5.7 GB of memory next to everything else |
| One container, SQLite | One user on one laptop: nothing else to run or repair |
| Stages one after another | Keeps memory below 1.2 GB |
| SFace for faces | Free for any use. A model seven times larger (AuraFace) was not better here |
| English only | The text model is 110 MB instead of 283 MB |

What would change with a larger library:

| Size | Change |
|---|---|
| Above about 10,000 pictures | Load pictures in the grid page by page |
| Above about 100,000 pictures | Replace the exact comparison with a vector index |
| Other languages | Use SigLIP 2: about 170 MB more, and the library is indexed again |
