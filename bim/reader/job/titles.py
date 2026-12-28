"""What the words of a drawing's title say: kind, storey, purpose, building, part of a floor (drawing reader, a whole job, step 1).
Plain code, no AI; the words are data (`front_words.json`). Design: architecture/design/bim-reader-job.md, "The drawing list as built".
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from bim.reader.job.storeys import (
    STOREY_WORDS,
    WORDS,
    coded_floor,
    said_twice,
    storeys_in,
)

KINDS = tuple(k for k, _ in WORDS["kinds"])
CODED = re.compile(r"([A-Z0-9]{1,6})-([A-Z0-9]{1,6})-([A-Z0-9]{2})-(?:DR|M2|M3|SH|SK|DWG|D)-([A-Z]?)", re.IGNORECASE)      # a sheet number by ISO 19650: maker, building, level, kind of file, trade
DATE = re.compile(r"\b\d{1,2}[/.]\d{1,2}[/.]\d{2,4}\b")
ONE_PART = 4                    # the rank of a plan of one flat or one room: "type 10" there is no building
MOST_WORDS = 10                  # a longer line is a sentence, not a title
MOST_STRANGE = 4                 # words of a title that no list knows
SCALE = re.compile(r"(?<![\d.:/])1\s*[:/]\s*(\d{1,4})(?![\d.:/])(?:\s*(?:@|at|on)?\s*\(?\s*(A[0-4])\b)?", re.IGNORECASE)
SCALES = {1, 2, 5, 10, 20, 25, 50, 75, 100, 125, 150, 200, 250, 300, 500, 750, 1000, 1250, 2500}
NOT_TO_SCALE = re.compile(r"\b(?:n\.?t\.?s\.?|not to scale)(?!\w)", re.IGNORECASE)
BUILDING = re.compile(r"\b(plots?|block|house|type|house type|unit|building|villa|flat|apartment)\s+((?:\d+[a-z]?|[a-z])(?:\s*(?:-|&|and|to|,)\s*\d+[a-z]?)*)\b", re.IGNORECASE)
PART = re.compile(r"\b(?:part|sheet|zone|area|sector)\s+(\d+|[a-z])(?:\s*(?:of|/)\s*(\d+))?\b|\b(\d+)\s*of\s*(\d+)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Said:
    """What one title says. An empty string: it does not say."""
    text: str
    kind: str = ""
    storeys: tuple[str, ...] = ()
    purpose: str = "general"
    rank: int = 0                  # 0: the plan to measure from, first; 9: never
    status: str = ""               # existing, proposed
    building: str = ""
    maker: str = ""                # where the building comes off the sheet's number: who drew it
    part: str = ""
    parts: int = 0                 # "part 1 of 2": two
    twice: tuple[int, str] | None = None      # a level's number and its floor, where the title says both


def plain(text: str) -> str:
    return " ".join(re.sub(r"[_\s]+", " ", text.lower()).strip(" .:-").split())


def has(text: str, phrases) -> bool:
    return any(re.search(rf"(?<![\w&]){re.escape(p)}(?![\w&])", text) for p in phrases)


def said(text: str) -> Said:
    """Every title is read the same way, the drawing's own or the sheet's."""
    low = plain(text)
    kind = next((k for k, ps in WORDS["kinds"] if has(low, ps)), "")
    storeys = storeys_in(low)
    if not kind and storeys and all(w in STOREY_WORDS or w.isdigit() for w in re.findall(r"[\w&-]+", low)):
        kind = "floor plan"                                           # "GROUND FLOOR" under a plan
    purpose, rank = next(((p, r) for p, r, ps in WORDS["purposes"] if ps and has(low, ps)), ("general", 0))
    status = next((s for s, ps in WORDS["status"].items() if has(low, ps)), "")
    if has(low, WORDS["status"]["proposed"]):
        status = "proposed"
    b, p = BUILDING.search(low), PART.search(low)
    return Said(text, kind, storeys, purpose, rank, status, " ".join(b[0].split()) if b and rank != ONE_PART else "", "", (p[1] or p[3] or "") if p else "", int(p[2] or p[4] or 0) if p else 0, said_twice(low))


def _known() -> set[str]:
    out = set(STOREY_WORDS)
    for group in ("kinds", "purposes"):
        out |= {w for row in WORDS[group] for p in row[-1] for w in p.split()}
    for ps in WORDS["status"].values():
        out |= {w for p in ps for w in p.split()}
    return out


KNOWN = _known()


def known(text: str) -> bool:
    """A name of a kind of drawing and nothing else: "Steelwork"."""
    return bool(said(text).kind) and all(w in KNOWN for w in re.findall(r"[^\W\d_]{2,}[\w&'-]*", plain(text)))


def is_title(text: str) -> bool:
    """Whether a printed line reads as a drawing's title: short, names a kind, few words that no list knows."""
    low = plain(text)
    words = re.findall(r"[^\W\d_]{2,}[\w&'-]*", low)
    if DATE.search(low) or has(low, WORDS["sentence_words"]) or not (has(low, WORDS["title_nouns"]) or set(low.split()) <= STOREY_WORDS):
        return False
    if not words or len(low.split()) > MOST_WORDS or low.endswith((",", ";")) or has(low, WORDS["level_words"]) and not has(low, ["plan", "layout"]):
        return False
    return bool(said(text).kind) and sum(w not in KNOWN for w in words) <= MOST_STRANGE


def coded(number: str) -> tuple[str, str, str, str]:
    """(building, storey, who drew it, trade) out of a sheet number that is built the ISO 19650 way, '' where it does not say."""
    m = CODED.search(number)
    if not m:
        return "", "", "", ""
    house = m[2].lower()
    return "" if house in WORDS["no_volume"] else house, coded_floor(m[3]), f"{m[1]}-{m[4]}".lower(), WORDS["trades"].get(m[4].lower(), "")


def kinds_in(text: str) -> tuple[str, ...]:
    """Every kind of drawing a title names: "Ground Floor Plan and Sections" two, "Reflected Ceiling Plan" one."""
    got = [next((k for k, ps in WORDS["kinds"] if has(s, ps)), "") for s in re.split(r"\s*(?:&|\band\b|[,/+;])\s*", plain(text))]
    return tuple(dict.fromkeys(k for k in got if k))


def joined_title(a: str, b: str) -> str:
    """Two lines, one under the other, as one title: "FIRST FLOOR" and "CEILING PLAN". '' where they are not: each names a kind of drawing, or one is no name."""
    both = f"{a} {b}"
    noun = [has(plain(s), WORDS["title_nouns"]) for s in (a, b)]
    words = [set(re.findall(r"[^\W\d_]{2,}[\w&'-]*", plain(s))) for s in (a, b)]
    status = {w for ps in WORDS["status"].values() for p in ps for w in p.split()}
    if all(words) and all(w <= KNOWN for w in words) and is_title(both) and (noun[0] != noun[1] or any(w <= status for w in words)):
        return both
    return ""


def scales_in(text: str) -> list[tuple[int, str]]:
    """Every scale printed in a text, with the paper size it is for ('1:50 @ A1'), or ''."""
    return [(int(m[1]), (m[2] or "").upper()) for m in SCALE.finditer(text) if int(m[1]) in SCALES]


__all__ = ["KINDS", "NOT_TO_SCALE", "WORDS", "Said", "coded", "has", "is_title", "joined_title", "kinds_in", "known", "plain", "said", "scales_in"]
