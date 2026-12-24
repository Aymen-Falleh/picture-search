"""Finds pictures by the words printed in them."""

import re
from dataclasses import dataclass

from app.db import connect

# Words that describe a picture or join a sentence say nothing about its printed text.
IGNORED = frozenset(
    [
        "a",
        "an",
        "the",
        "of",
        "in",
        "on",
        "at",
        "to",
        "for",
        "from",
        "by",
        "with",
        "and",
        "or",
        "is",
        "are",
        "was",
        "my",
        "me",
        "i",
        "it",
        "its",
        "this",
        "that",
        "about",
        "says",
        "saying",
        "said",
        "reading",
        "written",
        "word",
        "words",
        "text",
        "where",
        "which",
        "picture",
        "pictures",
        "photo",
        "photos",
        "image",
        "images",
        "pic",
        "pics",
        "screenshot",
        "show",
        "find",
    ]
)
QUOTED = re.compile(r"[\"“”]([^\"“”]+)[\"“”]")


@dataclass(frozen=True)
class Printed:
    coverage: float  # share of the meaningful words found in the picture, 0 to 1
    matched: int
    snippet: str


def split_quotes(sentence: str) -> tuple[str, list[str]]:
    """The sentence without its quoted parts, and those parts, which must be in the picture."""
    quotes = [" ".join(q.split()) for q in QUOTED.findall(sentence)]
    return " ".join(QUOTED.sub(" ", sentence).split()), [q for q in quotes if tokens(q)]


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def _phrase(words: list[str]) -> str:
    return '"' + " ".join(words) + '"'  # tokens hold only letters and digits, so this is safe


def find(sentence: str, quotes: list[str] | None = None) -> dict[int, Printed]:
    quotes = quotes or []
    wanted = [_phrase(tokens(q)) for q in quotes]
    loose = [w for w in dict.fromkeys(tokens(sentence)) if w not in IGNORED and len(w) > 1]
    terms = wanted or [_phrase([w]) for w in loose]
    if not terms:
        return {}
    hits: dict[int, int] = {}
    snippets: dict[int, str] = {}
    with connect() as db:
        for term in terms:
            for row in db.execute(
                "SELECT rowid, snippet(ocr, 0, '', '', '…', 12) AS part FROM ocr "
                "WHERE ocr MATCH ? AND rowid IN (SELECT id FROM photos WHERE missing=0)",
                (term,),
            ):
                hits[row["rowid"]] = hits.get(row["rowid"], 0) + 1
                snippets.setdefault(row["rowid"], " ".join(row["part"].split()))
    return {
        photo: Printed(n / len(terms), n, snippets[photo])
        for photo, n in hits.items()
        if not wanted or n == len(terms)
    }
