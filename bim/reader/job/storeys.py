"""Which floors a line of text names, and one numbering of the levels for a whole job: the only place that reads a storey (drawing reader, a whole job, step 1).
Plain code, no AI; the words are data (`front_words.json`). Design: architecture/design/bim-reader-job.md, "The drawing list as built", rule 4.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

WORDS: dict = json.loads(Path(__file__).with_name("front_words.json").read_text())
LEVELS: dict[str, float] = {name: level for name, level, _ in WORDS["storeys"]}      # storey: its height among the floors; whole for a counted floor
STOREYS = tuple(LEVELS)
PHRASES = sorted(((p, name) for name, _, ps in WORDS["storeys"] for p in ps), key=lambda x: -len(x[0]))      # the longest first: "lower ground" is no "ground"
STOREY_WORDS = {w for p, _ in PHRASES for w in p.split()} | set(WORDS["storey_filler"])
SCALE_LIKE = re.compile(r"\b\d+\s*[:/]\s*\d+")
CELLAR = re.compile(r"\bbasement(?:\s+(?:level|floor))?\s+(\d)\b(?!\s*(?:of|/))")
NTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\s+(?:floor|level)\b")
LETTER = re.compile(r"\b(?:level|floor|lvl)\s+(lg|ug|gf|g|b\d?)\b")
# not "Level 21.350", a height, nor "L10/330", a clause
NUMBER = re.compile(r"\b(?:levels?|floors?|lvl|l)\s*(-?\d{1,2})\b(?!\.\d|/\d)((?:\s*(?:-|to|&|and|,)\s*\d{1,2}\b(?!\s*(?:of|:)))*)")
BOTH = re.compile(r"\band\b|&|,|\bto\b|\+|/")


def _name(n: int) -> str:
    """The floor of a level counted from the ground."""
    return next((s for s, h in LEVELS.items() if h == n), f"basement {-n}" if n < 0 else f"floor {n}")


def _read(text: str) -> tuple[list[str], list[int], str]:
    """(floors named by words, floors named by numbers, what stands between them)."""
    low = SCALE_LIKE.sub(" ", " ".join(re.sub(r"[_\s]+", " ", text.lower()).split()))
    for p in WORDS["no_storey"]:                                     # "second fix", "loft conversion - first floor": not where the line names a floor besides
        rest = re.sub(rf"(?<!\w){re.escape(p)}(?!\w)", " | ", low)
        if rest != low and any(_read(rest)[:2]) or p in WORDS["never_storey"]:
            low = rest
    named: list[tuple[int, str]] = []

    def take(pattern: str | re.Pattern, name) -> None:
        nonlocal low
        for m in re.finditer(pattern, low):
            named.append((m.start(), name(m)))
        low = re.sub(pattern, lambda m: "|" + " " * (len(m[0]) - 1), low)
    take(CELLAR, lambda m: _name(-int(m[1])))
    take(LETTER, lambda m: WORDS["level_codes"].get(m[1], "ground"))
    take(NTH, lambda m: _name(int(m[1])))
    for p, s in PHRASES:
        take(rf"(?<![\w&]){re.escape(p)}(?![\w&])", lambda m, s=s: s)
    numbers = []
    for m in NUMBER.finditer(low):
        more = [int(x) for x in re.findall(r"\d+", m[2])]
        numbers += [int(m[1]), *(range(int(m[1]) + 1, more[-1] + 1) if more and re.search(r"-|to", m[2]) else more)]
        named.append((m.start(), ""))
    at = [i for i, _ in named]
    return list(dict.fromkeys(s for _, s in sorted(named) if s)), list(dict.fromkeys(numbers)), low[min(at):max(at) + 1] if at else ""


def storeys_in(text: str) -> tuple[str, ...]:
    """Every floor a line names; "level 1" where it gives a number. One floor said both ways ("Ground Floor - Level 0") goes by its word."""
    words, numbers, between = _read(text)
    if len(words) == len(numbers) == 1 and not BOTH.search(between):
        return tuple(words)
    return (*words, *(f"level {n}" for n in numbers))


def said_twice(text: str) -> tuple[int, str] | None:
    """(number, floor) where one title gives both for one floor."""
    words, numbers, between = _read(text)
    return (numbers[0], words[0]) if len(words) == len(numbers) == 1 and not BOTH.search(between) else None


def number_of(storey: str) -> int | None:
    m = re.fullmatch(r"level (-?\d+)", storey)
    return int(m[1]) if m else None


MISPRINT = 0.1


def ground_level(storeys: Iterable[str], twice: Iterable[tuple[int, str]]) -> int | None:
    """The number this job gives its ground floor. A title that says both settles it; else 0, where the job has a level 0, a level below it, or a floor called
    ground. None: nothing says, or titles disagree (more than one in ten: fewer are misprints); then a level keeps its number for a name."""
    names = set(storeys)
    said_ = Counter(n - int(LEVELS[s]) for n, s in twice if s in LEVELS and LEVELS[s] == int(LEVELS[s]) and s != "attic")
    grounds = {n for n, k in said_.items() if k > MISPRINT * said_.total()}
    if not grounds and ("ground" in names or any((n := number_of(s)) is not None and n <= 0 for s in names)):
        return 0
    return grounds.pop() if len(grounds) == 1 else None


def floor_of(storey: str, ground: int | None) -> str:
    """"level 2": its floor on a job whose ground floor has that number."""
    n = number_of(storey)
    return storey if n is None or ground is None else _name(n - ground)


def height(storey: str) -> tuple[float, str]:
    """To put floors in order, the lowest first."""
    if storey in LEVELS:
        return LEVELS[storey], ""
    n = re.search(r"-?\d+", storey)
    return (-float(n[0]) if storey.startswith("basement") else float(n[0])) if n else 999.0, storey


__all__ = ["LEVELS", "STOREYS", "STOREY_WORDS", "WORDS", "floor_of", "ground_level", "height", "number_of", "said_twice", "storeys_in"]
