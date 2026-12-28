"""Which floors a line of text names, and one numbering of the levels for a whole job: the only place that reads a storey (drawing reader, a whole job, step 1).
Plain code, no AI; the words are data (`front_words.json`). Design: architecture/design/bim-reader-job.md, "The drawing list as built", rule 4.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

WORDS: dict = json.loads(Path(__file__).with_name("front_words.json").read_text())
LEVELS: dict[str, float] = {name: level for name, level, _ in WORDS["storeys"]}      # storey: its height among the floors; whole for a counted floor
STOREYS = tuple(LEVELS)
PHRASES = sorted(((p, name) for name, _, ps in WORDS["storeys"] for p in ps), key=lambda x: -len(x[0]))      # the longest first: "lower ground" is no "ground"
STOREY_WORDS = {w for p, _ in PHRASES for w in p.split()} | set(WORDS["storey_filler"])
SCALE_LIKE = re.compile(r"\b\d+\s*[:/]\s*\d+")
CELLAR = re.compile(r"\bbasement(?:\s+(?:level|floor))?\s+([1-9])\b(?!\s*(?:of|/))")
NTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\s+(?:floor|level)\b")
CODE = r"(?:lg|ug|gf|g|b\d{0,2})"
LETTER = re.compile(rf"\b(?:levels?|floors?|lvl)\s+(?=[\d\s,&-]*(?:\s*(?:to|and)\s*)?{CODE}\b)({CODE}|\d{{1,2}})\b((?:\s*(?:-|to|&|and|,)\s*(?:{CODE}|\d{{1,2}})\b(?!\s*(?:of|:)))*)")
# not "Level 21.350", a height, nor "L41/12", a clause
NUMBER = re.compile(r"\b(?:levels?|floors?|lvl|l)\s*(-?\d{1,2})\b(?!\.\d|/\d)((?:\s*(?:-|to|&|and|,)\s*\d{1,2}\b(?!\s*(?:of|:)))*)")
RANGE = re.compile(r"\s+to\s+|-")                      # "first to third", "1st-3rd"; not "ground floor - first floor"
STREET = re.compile(r"\b\w+\s+(?:avenue|street|road|lane|drive|close|way|crescent)\b")      # "12 First Avenue"
BOTH = re.compile(r"\band\b|&|,|\bto\b|\+|/")


def _name(n: int) -> str:
    """The floor of a level counted from the ground."""
    return next((s for s, h in LEVELS.items() if h == n), f"basement {-n}" if n < 0 else f"floor {n}")


def coded_floor(code: str) -> str:
    """The floor of a level's code: "B1", "LG", and in a sheet number "02", counted from the ground. '' where no list knows it: never the likeliest."""
    code = code.lower()
    if code in WORDS["level_codes"]:
        return WORDS["level_codes"][code]
    if m := re.fullmatch(r"b0?([1-9]\d?)|(\d\d)", code):
        return _name(-int(m[1]) if m[1] else int(m[2]))
    return ""


def _run(first: str, more: str) -> tuple[list[str], list[int]]:
    """"B1 to B3", "B1, G and 2": (floors, level numbers). One code that nobody knows, and the whole run names none."""
    codes = [first, *re.findall(rf"{CODE}|\d+", more)]
    floors, numbers = [coded_floor(c) for c in codes if not c.isdigit()], [int(c) for c in codes if c.isdigit()]
    if not all(floors):
        return [], []
    at = [LEVELS.get(f, -float(re.sub(r"\D", "", f) or 0)) for f in floors]
    if len(at) == 2 and not numbers and re.search(r"-|to", more) and all(h == int(h) for h in at):
        a, b = map(int, at)
        floors = [_name(n) for n in range(a, b + (1 if b >= a else -1), 1 if b >= a else -1)]
    return floors, numbers


@dataclass(frozen=True)
class Read:
    """The floors one line names, and where they stand in it."""
    words: tuple[str, ...]                       # floors named by words or codes
    numbers: tuple[int, ...]                     # and by a level's number
    between: str
    spans: tuple[tuple[int, int], ...]           # in the line as `flat` leaves it


def flat(text: str) -> str:
    return " ".join(re.sub(r"[_\s]+", " ", text.lower()).strip(" .:-").split())


def _out(pattern: str | re.Pattern, low: str, mark: str = " ") -> str:
    """Taken out, and every other sign stays where it stood."""
    return re.sub(pattern, lambda m: mark + " " * (len(m[0]) - 1), low)


def read_floors(text: str) -> Read:
    low = _out(STREET, _out(SCALE_LIKE, flat(text)))
    for p in WORDS["no_storey"]:                                     # "second fix", "loft conversion - first floor": not where the line names a floor besides
        rest = _out(rf"(?<!\w){re.escape(p)}(?!\w)", low, "|")
        if rest != low and (p in WORDS["never_storey"] or read_floors(rest).spans):
            low = rest
    named: list[tuple[int, int, tuple[str, ...]]] = []

    def take(pattern: str | re.Pattern, name) -> None:
        nonlocal low
        for m in re.finditer(pattern, low):
            named.append((m.start(), m.end(), name(m)))
        low = _out(pattern, low, "|")
    take(CELLAR, lambda m: (_name(-int(m[1])),))
    numbers: list[int] = []
    for m in LETTER.finditer(low):
        floors, more = _run(m[1], m[2])
        if floors or more:
            named.append((m.start(), m.end(), tuple(floors)))
        numbers += more
    low = LETTER.sub(lambda m: ("&" if m[2] else "|") + " " * (len(m[0]) - 1), low)
    take(NTH, lambda m: (_name(int(m[1])),))
    for p, s in PHRASES:
        take(rf"(?<![\w&]){re.escape(p)}(?![\w&])", lambda m, s=s: (s,))
    for m in NUMBER.finditer(low):
        more = [int(x) for x in re.findall(r"\d+", m[2])]
        numbers += [int(m[1]), *(range(int(m[1]) + 1, more[-1] + 1) if more and re.search(r"-|to", m[2]) else more)]
        named.append((m.start(), m.end(), ()))
    named.sort()
    words: list[str] = []
    for k, (start, _, floors) in enumerate(named):                   # "first to third floor": the second too
        if k and floors and words and RANGE.fullmatch(low[named[k - 1][1]:start].replace("|", " ")) and named[k - 1][2]:
            words += _fill(words[-1], floors[0])
        words += floors
    return Read(tuple(dict.fromkeys(words)), tuple(dict.fromkeys(numbers)), low[named[0][0]:named[-1][0] + 1] if named else "", tuple((a, b) for a, b, _ in named))


def _fill(a: str, b: str) -> list[str]:
    """The floors between two; none where one of them is no whole number of floors from the ground."""
    x, y = height(a)[0], height(b)[0]
    whole = x == int(x) and y == int(y) and "attic" not in (a, b)
    return [_name(n) for n in range(int(min(x, y)) + 1, int(max(x, y)))] if whole else []


def storeys_in(text: str) -> tuple[str, ...]:
    """Every floor a line names; "level 1" where it gives a number. One floor said both ways ("Ground Floor - Level 0") goes by its word."""
    got = read_floors(text)
    if len(got.words) == len(got.numbers) == 1 and not BOTH.search(got.between):
        return got.words
    return (*got.words, *(f"level {n}" for n in got.numbers))


def said_twice(text: str) -> tuple[int, str] | None:
    """(number, floor) where one title gives both for one floor."""
    got = read_floors(text)
    return (got.numbers[0], got.words[0]) if len(got.words) == len(got.numbers) == 1 and not BOTH.search(got.between) else None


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


__all__ = ["LEVELS", "STOREYS", "STOREY_WORDS", "WORDS", "coded_floor", "flat", "floor_of", "ground_level", "height", "number_of", "read_floors", "said_twice", "storeys_in"]
