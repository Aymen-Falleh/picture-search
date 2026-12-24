"""Finds known names in a sentence: "me and Sam at the beach" -> both people, "at the beach"."""

import re
from dataclasses import dataclass, field

FILLER = re.compile(
    r"^(?:(?:please|show|find|get|give|search|look(?:ing)?|for|i|i'm|im|am|want|me|us|all|any|some|"
    r"the|a|an|of|with|and|or|only|just|both|together|alone|either|where|when|we|we're|are|is|"
    r"my|photos?|pictures?|pics?|images?|shots?|selfies?)\b[\s,]*)+",
    re.IGNORECASE,
)
LEADING_REQUEST = re.compile(
    r"^\s*(?:please\s+)?(?:(?:show|find|get|give)\s+me|i(?:'m| am)?\s+(?:want|look(?:ing)? for))\b",
    re.IGNORECASE,
)
MARK = "\x00"
QUOTED = re.compile(r"[\"“”][^\"“”]+[\"“”]")
KEPT = re.compile(r"\x01(\d+)\x01")


@dataclass
class Parsed:
    text: str
    subjects: list[int] = field(default_factory=list)
    mode: str = "together"  # together | any | only
    # Each entry is one thing that was named; "my cat" can be any of several cats.
    named: list[list[int]] = field(default_factory=list)


def parse(sentence: str, names: dict[str, list[int]]) -> Parsed:
    """names: lower-case name, alias or "my cat" -> the subjects it can mean."""
    body = LEADING_REQUEST.sub(" ", sentence)  # the "me" in "show me" is not a person
    quotes: list[str] = []

    def keep(match: re.Match) -> str:  # quoted words are printed words, never names
        quotes.append(match[0])
        return f"\x01{len(quotes) - 1}\x01"

    body = QUOTED.sub(keep, body)
    subjects: list[int] = []
    named: list[list[int]] = []
    if names:
        words = sorted(names, key=len, reverse=True)
        pattern = r"(?<![\w])(" + "|".join(re.escape(w) for w in words) + r")(?:'s)?(?![\w])"

        def note(match: re.Match) -> str:
            ids = names[match[1].lower()]
            if ids not in named:
                named.append(ids)
            subjects.extend(i for i in ids if i not in subjects)
            return MARK

        body = re.sub(pattern, note, body, flags=re.IGNORECASE)
    if not subjects:
        return Parsed(" ".join(sentence.split()))

    # Only words next to the names decide the mode: "me and Sam or a dog" stays together.
    mode = "together"
    if re.search(
        rf"\b(?:only|just)\s+{MARK}|{MARK}\s+(?:alone|only|by (?:my|him|her|them)sel)",
        body,
        re.IGNORECASE,
    ):
        mode = "only"
    elif (len(named) == 1 and len(named[0]) > 1) or re.search(
        rf"{MARK}\s*,?\s*or\s+{MARK}|\beither\b", body, re.IGNORECASE
    ):
        mode = "any"
    body = re.sub(
        rf"{MARK}\s+(?:alone|only|together|by \w+sel(?:f|ves))\b", MARK, body, flags=re.IGNORECASE
    )
    body = re.sub(
        rf"(?:\b(?:only|just|both|either|with|and|or|of)\s+)*{MARK}[\s,]*",
        f" {MARK} ",
        body,
        flags=re.IGNORECASE,
    )
    parts = [" ".join(p.split()) for p in body.split(MARK)]
    rest = " ".join(p for p in parts if p and p.lower() not in {"and", "or", "with", ","})
    rest = FILLER.sub("", rest + " ").strip(" ,.?!")
    rest = KEPT.sub(lambda m: quotes[int(m[1])], rest)
    return Parsed(rest, subjects, mode, named)
