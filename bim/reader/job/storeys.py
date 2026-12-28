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
PHRASES = sorted(((p, name) for name, _, ps in WORDS["storeys"] for p in ps), key=lambda x: -len(x[0]))      # the longest first: "lower ground" is no "ground"
STOREY_WORDS = {w for p, _ in PHRASES for w in p.split()} | set(WORDS["storey_filler"])
JOIN = r"\s*(?:,\s*)?(?:-|\bto\b|&|\band\b|,|/|\+)\s*"
CODE = rf"(?:-?\d+(?:\.\d+)?[a-z]?\d*|[a-z]{{1,2}}\d{{1,3}}[a-z]?|[a-z]|{'|'.join(WORDS['numbers'])})(?![\w&]|\.\d|-[a-z]{{2}})"      # a number, a letter alone, or the two together: "2", "-1", "7a", "P01", "two"
NO_VALUE = re.compile(rf"\b\d+\s*(?:{'|'.join(WORDS['counted'])})\b|\b\d{{1,2}}[/.]\d{{1,2}}[/.]\d{{2,4}}\b|\b1\s?[:/]\s?(?:\d,\d{{3}}|\d{{2,4}})\b|\b1:\d\b|\b\d+\.\d{{2,}}|(?<=')s\b|\b(?:{'|'.join(WORDS['no_value'])})(?![\w&])")      # "3 bed", a date, a scale, a height, "n/a"
PHRASE = "|".join(re.escape(p) for p, _ in PHRASES)
LEVEL = r"(?:(?:levels?|lvl)(?:\s+|\s*:\s*(?=-?\d)|(?=-?\d))|floors?\s+)"
NTH = r"\d{1,2}(?:st|nd|rd|th)(?:\s+(?:floor|level))?"
FLOOR = rf"(?:basement(?:\s+(?:level|floor))?\s+\d{{1,2}}|(?:{LEVEL})?(?:{PHRASE}|{NTH})|{LEVEL}(?!(?:{'|'.join(WORDS['no_codes'])})\b|a[0-4]\b)(?:{CODE}|[a-z]{{2}})|(?:l|(?:levels?|lvl)\s*)-?\d{{1,2}})(?![\w]|\.\d|&e\b)"
A_RUN = re.compile(rf"(?<![\w&/.]){FLOOR}(?:{JOIN}(?:{FLOOR}|{CODE}|(?:{'|'.join(WORDS['level_codes'])})\b)(?!\s*of\s*\d))*")      # "Levels B1, G and 2", "first to third floor"
TWICE = re.compile(rf"(?!levels|floors){FLOOR}\s*-\s*(?!levels|floors){FLOOR}")      # "Ground Floor - Level 0" may be one floor said both ways; any other dash is a "to"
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


@dataclass(frozen=True)
class Read:
    """The floors one line names, and where they stand in it."""
    words: tuple[str, ...]                       # floors named by words or codes
    numbers: tuple[int, ...]                     # and by a level's number
    spans: tuple[tuple[int, int], ...]           # in the line as `flat` leaves it
    unknown: str = ""                            # a level it names that no list knows
    twice: bool = False                          # one floor, by its word and by its number


def flat(text: str) -> str:
    return " ".join(re.sub(r"[_\s]+", " ", re.sub("[\u2010-\u2015]", "-", text.lower())).strip(" .:-").split())


def _out(pattern: str | re.Pattern, low: str, mark: str = " ") -> str:
    """Taken out, and every other sign stays where it stood."""
    return re.sub(pattern, lambda m: (mark + " " * len(m[0]))[:len(m[0])], low)


def codes_only(text: str) -> str:
    """The line without the numbers that are no value: "3 bed", dates, scales, heights; every other sign stays where it stood."""
    return _out(NO_VALUE, text, "|")


def left_over(low: str, spans: Iterable[tuple[int, int]]) -> str:
    """The one rule: a code no reading used that stands by a value read there, straight behind it or joined to it. Then the value is not read."""
    for a, b in spans:
        low = low[:a] + "\u00a7" * (b - a) + low[b:]
    m = re.search(rf"\u00a7(?:{JOIN}|\s+)(?!a[0-4]\b){CODE}(?!\s*of\s*\d)|(?<![\w.-])[a-z]\d{{0,2}}-\u00a7|(?<![\w.]){CODE}\s*(?:\bto\b|&|\band\b|\+)\s*\u00a7", low)
    return m[0].strip("\u00a7 ") if m else ""


def _floor(text: str, before: str) -> str | int:
    """One floor of a run: its name, or a level's number; '' where no list knows it."""
    code = re.sub(rf"^(?:{LEVEL}|l(?=-?\d))(?=\S)", "", text)
    code = WORDS["numbers"].get(code, code)
    if name := next((s for p, s in PHRASES if p in (text, code)), ""):
        return name
    if m := re.fullmatch(r"basement.*?(\d+)|(\d+)(?:st|nd|rd|th).*", code):
        return _name(-int(m[1]) if m[1] else int(m[2])) if m[1] != "0" else ""
    if re.fullmatch(r"\d", text) and re.match(r"basement.*\d", before):      # "Basement 1 and 2"
        return _name(-int(code))
    return int(code) if re.fullmatch(r"-?\d{1,2}", code) else coded_floor(code)


def _run(text: str) -> list[str | int]:
    """The floors of a run in the order they stand, those between a "to" filled in. One nobody knows, and the whole run names none."""
    out: list[str | int] = []
    pos, before = 0, ""
    while m := re.compile(rf"({JOIN})?({FLOOR}|{CODE}|\w+)").match(text, pos):
        by, here = (m[1] or "").strip(", "), _floor(m[2], before)
        if here == "" or by == "/" and re.fullmatch(CODE, m[2]):      # "1/2": two floors, or the first of two sheets
            return []
        if out and by in ("-", "to") and (by == "to" or type(out[-1]) is type(here) or not TWICE.fullmatch(f"{before}-{m[2]}")):
            if "attic" in (out[-1], here):                            # nobody can tell how many lie below it
                return []
            out += _fill(out[-1], here)
        out.append(here)
        pos, before = m.end(), before if m[2].isdigit() else m[2]
    return out if pos == len(text) else []


def read_floors(text: str) -> Read:
    low = _out(STREET, codes_only(flat(text)))
    for p in WORDS["no_storey"]:                                     # "second fix", "loft conversion - first floor": not where the line names a floor besides
        rest = _out(rf"(?<!\w){re.escape(p)}(?!\w)", low, "|")
        if rest != low and (p in WORDS["never_storey"] or read_floors(rest).spans):
            low = rest
    runs = [(m.start(), m.end(), _run(m[0])) for m in A_RUN.finditer(low)]
    spans = tuple((a, b) for a, b, _ in runs)
    items = list(dict.fromkeys(i for *_, r in runs for i in r))
    unknown = next((low[a:b] for a, b, r in runs if not r), "") or left_over(low, spans)
    words, numbers = tuple(i for i in items if isinstance(i, str)), tuple(i for i in items if isinstance(i, int))
    return Read(words, numbers, spans, unknown, len(words) == len(numbers) == 1 and bool(TWICE.fullmatch(low[slice(*spans[0])]) if len(spans) == 1 else not BOTH.search(low[spans[0][1]:spans[-1][0]])))


def _fill(a: str | int, b: str | int) -> list[str | int]:
    """What lies between two of a run: floors, or level numbers where one of the two is a number and they lie over the ground."""
    x, y = (float(i) if isinstance(i, int) else height(i)[0] for i in (a, b))
    between = [n for n in range(int(min(x, y)) - 1, int(max(x, y)) + 1) if min(x, y) < n < max(x, y)]
    counted = [isinstance(i, int) for i in (a, b)]
    return [n if all(counted) or any(counted) and n > 0 else _name(n) for n in (between if x <= y else between[::-1])]


def storeys_in(text: str) -> tuple[str, ...]:
    """Every floor a line names; "level 1" where it gives a number. One floor said both ways ("Ground Floor - Level 0") goes by its word."""
    got = read_floors(text)
    return got.words if got.twice else (*got.words, *(f"level {n}" for n in got.numbers))


def said_twice(text: str) -> tuple[int, str] | None:
    """(number, floor) where one title gives both for one floor."""
    got = read_floors(text)
    return (got.numbers[0], got.words[0]) if got.twice else None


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


__all__ = ["CODE", "JOIN", "LEVELS", "STOREY_WORDS", "WORDS", "coded_floor", "codes_only", "flat", "floor_of", "ground_level", "height", "left_over", "number_of", "read_floors", "said_twice", "storeys_in"]
