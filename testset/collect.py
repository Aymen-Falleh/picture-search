"""Collect openly licensed test pictures from Wikimedia Commons (standard library only).

    python testset/collect.py plan      # search Commons, write testset/manifest.json
    python testset/collect.py fetch     # download the pictures listed in the manifest

Add "pets" for the separate set of famous cats and dogs with several pictures each, used only
to measure how well one animal is told from another:

    python testset/collect.py plan pets

Both steps can be stopped and run again: finished groups and files are skipped.
The manifest (source, author, licence) is committed; the pictures are not.
"""

import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
MANIFEST = HERE / "manifest.json"
IMAGES = HERE / "images"
API = "https://commons.wikimedia.org/w/api.php"
AGENT = "picture-search-testset/0.1"
OPEN_LICENCE = re.compile(r"^(public domain|pd\b|cc0|cc[ -]by(-sa)?[ -]\d)", re.IGNORECASE)

# group -> (Commons search or "category:Name", how many pictures)
GROUPS = {
    "portrait-koch": ("category:Portraits of Christina Koch for Artemis 2", 4),
    "portrait-hansen": ("category:Portraits of Jeremy Hansen for Artemis 2", 4),
    "portrait-glover": ("category:Portraits of Victor J. Glover for Artemis 2", 4),
    "portrait-wiseman": ("category:Portraits of Gregory R. Wiseman for Artemis 2", 4),
    "crew-koch": ('incategory:"Christina Koch"', 35),
    "crew-hansen": ('incategory:"Jeremy Hansen"', 30),
    "crew-glover": ('incategory:"Victor J. Glover"', 25),
    "crew-wiseman": ('"Reid Wiseman" astronaut', 25),
    "crew-together": ('"Artemis II" crew', 15),
    "cat-sofa": ("cat sofa", 12),
    "cat-tuxedo": ("tuxedo cat", 10),
    "cat-ginger": ("category:Red tabby cats", 12),
    "dog-beach": ("dog beach", 10),  # mostly places named Dog Beach: useful distractors
    "dogs": ("category:Dogs on beaches", 12),
    "beach-sunset": ("beach sunset", 10),
    "snow-mountain": ("snow mountain", 10),
    "city-night": ("city skyline night", 10),
    "bicycle": ("category:Parked bicycles", 8),
    "birthday-cake": ("birthday cake candles", 8),
    "pizza": ("pizza plate", 8),
    "red-car": ("red car", 8),
    "forest-path": ("forest path autumn", 8),
    "books": ("bookshelf books", 8),
    "guitar": ("category:Acoustic guitars", 8),
    "chart": ('deepcat:"Bar charts"', 15),
    "diagram": ("labelled diagram english", 12),
    "sign": ("street sign english text", 10),
}

PETS = {
    "cat-larry": ("category:Larry (cat)", 8),
    "cat-palmerston": ("category:Palmerston (cat)", 8),
    "cat-socks": ("category:Socks (cat)", 8),
    "cat-gli": ("category:Gli (cat)", 8),
    "cat-grumpy": ("category:Grumpy Cat", 8),
    "dog-bo": ("category:Bo (dog)", 8),
    "dog-sunny": ("category:Sunny (dog)", 8),
    "dog-barney": ("category:Barney (dog)", 8),
}


def get(url: str, timeout: int = 30) -> bytes:
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": AGENT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 60) if wait.isdigit() else 2 ** (attempt + 1))
        except (OSError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError("unreachable")


def plain(value: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split())[:200]


def api(params: dict) -> dict:
    """Commons reports overload as HTTP 200 with an "error" body, so check for it."""
    for attempt in range(6):
        reply = json.loads(get(f"{API}?{urllib.parse.urlencode(params)}"))
        if "error" not in reply:
            return reply
        code = reply["error"].get("code", "unknown")
        if "too-busy" not in code and code not in ("ratelimited", "maxlag"):
            break
        if attempt < 5:
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Commons error: {code}")


def search(query: str, want: int) -> list[dict]:
    params = {
        "action": "query",
        "format": "json",
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1280,
    }
    if query.startswith("category:"):
        params |= {
            "generator": "categorymembers",
            "gcmtitle": "Category:" + query.removeprefix("category:"),
            "gcmtype": "file",
            "gcmlimit": min(want * 3, 50),
        }
    else:
        params |= {
            "generator": "search",
            "gsrsearch": f"{query} filetype:bitmap",
            "gsrnamespace": 6,
            "gsrlimit": min(want * 2, 50),
        }
    pages = api(params).get("query", {})
    found = []
    for page in sorted(
        pages.get("pages", {}).values(), key=lambda p: (p.get("index", 0), p["title"])
    ):
        info = page.get("imageinfo", [{}])[0]
        meta = {k: v.get("value", "") for k, v in info.get("extmetadata", {}).items()}
        licence = plain(str(meta.get("LicenseShortName", "")))
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if not OPEN_LICENCE.match(licence) or min(info["width"], info["height"]) < 400:
            continue
        found.append(
            {
                "title": page["title"],
                "page": info["descriptionurl"],
                "url": info.get("thumburl") or info["url"],
                "author": plain(str(meta.get("Artist", ""))) or "unknown",
                "licence": licence,
                "licence_url": str(meta.get("LicenseUrl", "")),
            }
        )
    return found[:want]


def save(entries: dict[str, dict]) -> None:
    tmp = MANIFEST.with_suffix(".tmp")
    tmp.write_text(json.dumps(list(entries.values()), indent=1, ensure_ascii=False) + "\n")
    tmp.replace(MANIFEST)


def load() -> dict[str, dict]:
    if not MANIFEST.exists():
        return {}
    return {e["title"]: e for e in json.loads(MANIFEST.read_text())}


def plan() -> int:
    entries = load()
    done = {g for e in entries.values() for g in e["groups"]}
    failed = 0
    for group, (query, want) in GROUPS.items():
        if group in done:
            continue
        try:
            found = search(query, want)
            if not found:
                raise RuntimeError("no usable pictures found")
        except (OSError, RuntimeError, ValueError, KeyError) as e:
            failed += 1
            print(f"{group}: FAILED {e}", flush=True)
            continue
        for item in found:
            if item["title"] in entries:
                entries[item["title"]]["groups"].append(group)
                continue
            digest = hashlib.sha1(item["title"].encode()).hexdigest()[:10]
            ext = ".png" if item["url"].lower().endswith(".png") else ".jpg"
            entries[item["title"]] = {"file": digest + ext, "groups": [group], **item}
        save(entries)
        print(f"{group}: {len(found)}", flush=True)
        time.sleep(0.5)
    print(f"{len(entries)} pictures planned, {failed} groups failed")
    return 1 if failed else 0


def fetch() -> int:
    IMAGES.mkdir(exist_ok=True)
    todo = [e for e in load().values() if not (IMAGES / e["file"]).exists()]
    # Commons prefers resized pictures; full originals go last and more slowly.
    original = {e["file"]: "/thumb/" not in e["url"] for e in todo}
    todo.sort(key=lambda e: original[e["file"]])

    def one(entry: dict) -> str | None:
        try:
            data = get(entry["url"], timeout=60)
            if not data.startswith((b"\xff\xd8", b"\x89PNG")):
                return f"{entry['title']}: not a JPEG or PNG"
            part = IMAGES / (entry["file"] + ".part")
            part.write_bytes(data)
            part.replace(IMAGES / entry["file"])
        except (OSError, RuntimeError, ValueError, KeyError) as e:
            return f"{entry['title']}: {e}"
        return None

    errors = []
    for entry in todo:
        if error := one(entry):
            errors.append(error)
            if "429" in error and len(errors) >= 3:
                errors.append("Commons asked us to slow down: run fetch again later")
                break
        time.sleep(8 if original[entry["file"]] else 1.5)
    print(
        f"{sum((IMAGES / e['file']).exists() for e in todo)} of {len(todo)} downloaded",
        *errors[:20],
        sep="\n",
    )
    return 1 if errors else 0


if __name__ == "__main__":
    steps = {"plan": plan, "fetch": fetch}
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in steps or sys.argv[2:] not in ([], ["pets"]):
        sys.exit(__doc__)
    if sys.argv[2:]:
        GROUPS, MANIFEST, IMAGES = PETS, HERE / "manifest-pets.json", HERE / "images-pets"
    sys.exit(steps[sys.argv[1]]())
