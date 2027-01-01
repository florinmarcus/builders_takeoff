"""What a replay says beside the rooms, by floor (W1.515, issue 438 step 1c): the length round the outside, the metres of outside wall held, whether they close, and
the count of doors; and the doubts on the totals and what is not measured (W1.525, step 1d). Design: architecture/design/evals.md, "Replay". Each is same, moved or not comparable, in the same words as a room. What is said holds counts
and metres, never a place."""
from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

MOVED_M = 0.05                            # less is no move
NEAR_M = 0.3                              # a wall or a door this near a thing the AI was never shown may have been settled by it
# the names of the list's lines, the same in every version so far (`bim/joblist/doubts.py`); a version that names them otherwise is told, never passed
HELD, ROUND, DOORS = "Outside wall, length along the middle", "Outside wall, length round the outside", {"inside doors": "Inside door", "outside doors": "Outside door"}
OUTSIDE = "outside walls"
TOTALS, MISSING, WHOLE, TOTAL = "doubts on totals", "not measured", "whole house", "All rooms listed"
AGREE = "readings agree"                  # the one state of a line that says nothing against it
SAME, MOVED, NOT = "same", "moved", "not comparable"
MAKES_A_WALL = ("trace", "look")          # the calls whose things may be, or may become, an outside wall
MAKES_A_DOOR = ("words", "near")          # and a door


@dataclass
class Outside:
    """One floor. `held`: metres of outside wall along the middle; `round`: along the outside face, of those that close. `is_open`: some do not. `asked`: the doubts on those two lines."""
    held: float | None = None
    round: float | None = None
    is_open: bool = False
    asked: list[str] = field(default_factory=list)
    doors: dict[str, int] = field(default_factory=dict)              # by the two names above
    walls: list = field(default_factory=list)                        # the faces of the outside walls, and
    door_at: list = field(default_factory=list)                      # where the doors stand: kept to see what was near, never said
    spoken: bool = False                  # a list speaks of this floor: then no line of it means none, and not "nobody looked"
    unnamed: list[str] = field(default_factory=list)                     # what the list holds, and has no line of a name we know


@dataclass
class Told:
    """What the list says of a floor, or of the whole house, beside its lines. `doubts`: by the item of each total, and by its block where there are several, the kinds of doubt on it, with its state where that is a doubt too, as read by eye. `missing`: by what
    stands before the colon, our own words, a hash of each name under "Not measured": behind the colon a room's name may stand."""
    doubts: dict[str, list[str]] = field(default_factory=dict)
    missing: dict[str, list[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class Beside:
    house: str
    floor: str
    of: str
    result: str
    what: str
    before: str
    after: str


def read(got: Mapping, storey: str, into: Outside | None = None) -> Outside:
    """One list's walls and doors of a floor. A house of two blocks has a list each: `into` is what the first one gave."""
    out = into or Outside()
    out.spoken = True
    lines = [x for x in got["lines"] if x["storey"] == storey]
    held, girth = ([x for x in lines if x["item"] == item] for item in (HELD, ROUND))
    if held:
        out.held = (out.held or 0) + sum(x["quantity"] for x in held)
        out.is_open |= not girth
    if girth:
        out.round = (out.round or 0) + sum(x["quantity"] for x in girth)
    out.asked = sorted({*out.asked, *(q for x in (*held, *girth) for q in x["asked"]), *(["in no total"] if any(x.get("apart") for x in (*held, *girth)) else [])})
    walls = [w["faces"] for w in got.get("walls", {}).values() if w["storey"] == storey and w["external"]]
    at = [d["at"] for d in got.get("doors", {}).values() if d["storey"] == storey and d["kind"] == "door"]
    for name, item in DOORS.items():
        out.doors[name] = out.doors.get(name, 0) + round(sum(x["quantity"] for x in lines if x["item"] == item))
    out.walls += walls
    out.door_at += at
    if walls and out.held is None:
        out.unnamed.append(OUTSIDE)
    if any(x.get("unit") == "nr" and "door" in x["item"].lower() and x["item"] not in DOORS.values() for x in lines):
        out.unnamed.append("doors")
    return out


def compare(house: str, floor: str, a: Outside, b: Outside, whole: str, unsure: Sequence[tuple[str, Sequence[float]]]) -> Iterator[Beside]:
    """`whole`: why nothing of this floor can be compared. `unsure`: each thing the AI was never shown, by its kind of call and a place of it."""
    if a.held is not None or b.held is not None or (a.spoken and b.spoken) or OUTSIDE in (*a.unnamed, *b.unnamed):
        what = _walls_moved(a, b)
        why = whole or _renamed(a, b, OUTSIDE) or _wall_unsure(a, b, unsure)
        yield Beside(house, floor, OUTSIDE, NOT if why else MOVED if what else SAME, "; ".join(x for x in (why, *what) if x), _walls_said(a), _walls_said(b))
    for name in DOORS:
        n, m = a.doors.get(name, 0), b.doors.get(name, 0)
        if n or m or (a.spoken and b.spoken) or "doors" in (*a.unnamed, *b.unnamed):
            why = whole or _renamed(a, b, "doors") or _door_unsure(a, b, unsure)
            what = f"{abs(m - n)} {'more' if m > n else 'less'}" if m != n else ""
            yield Beside(house, floor, name, NOT if why else MOVED if what else SAME, "; ".join(x for x in (why, what) if x), str(n), str(m))


def read_told(got: Mapping, storey: str | None, into: Told | None = None, block: str = "") -> Told:
    """`storey` None: the whole house. `block`: which list it is, of a house in blocks; the totals of each stay apart, so that what one loses is not hidden by another."""
    out = into or Told()
    for x in got["lines"]:
        if x["what"] == TOTAL and x["storey"] == (storey or "Whole house"):
            waits = any(y.get("waits") for y in got["lines"] if y["item"] == x["item"] and storey in (None, y["storey"]))          # `asked` leaves out what a person is asked
            out.doubts[f"block {block}, {x['item']}" if block else x["item"]] = sorted({*x["asked"], *(["waits for an answer"] if waits else []), x.get("status", AGREE)} - {AGREE})
    for x in got.get("not_measured", ()):
        if x["storey"] == storey:
            kind, _, rest = x["name"].partition(":")
            rest = re.sub(r"\d+(?:[.,]\d+)?(?= m2)", "#", rest)          # the size of a space is not what is asked here; a count, or a room's number, is
            out.missing[kind] = sorted([*out.missing.get(kind, ()), hashlib.sha256(rest.encode()).hexdigest()[:12]])
    return out


def compare_told(house: str, floor: str, a: Told, b: Told, whole: str) -> Iterator[Beside]:
    """By kind, never by the words: new wording alone is no move."""
    doubts = []
    for item in sorted({*a.doubts, *b.doubts}):
        old, new = a.doubts.get(item), b.doubts.get(item)
        if old is None or new is None:
            doubts.append(f"{item}: {'a' if old is None else 'no'} total now")
        else:
            doubts += [f"{item}: a doubt less: {q}" for q in old if q not in new] + [f"{item}: a doubt more: {q}" for q in new if q not in old]
    gone = []
    for kind in sorted({*a.missing, *b.missing}):
        old, new = a.missing.get(kind, []), b.missing.get(kind, [])
        if old != new:
            n = len(new) - len(old)
            gone.append(f"{abs(n)} {'more' if n > 0 else 'less'}: {kind}" if n else f"another one: {kind}")
    for of, what, x, y in ((TOTALS, doubts, a.doubts, b.doubts), (MISSING, gone, a.missing, b.missing)):
        yield Beside(house, floor, of, NOT if whole else MOVED if what else SAME, "; ".join(w for w in (whole, *what) if w), *(str(sum(map(len, z.values()))) for z in (x, y)))


def _renamed(a: Outside, b: Outside, what: str) -> str:
    return f"a version holds {what}, and its list has no line of a name we know" if what in (*a.unnamed, *b.unnamed) else ""


def _walls_moved(a: Outside, b: Outside) -> list[str]:
    if a.held is None and b.held is None:
        return []
    if b.held is None:
        return ["gone"]
    if a.held is None:
        return ["new"]
    out = []
    if a.is_open != b.is_open:
        out.append("open now" if b.is_open else "closed now")
    elif abs((a.round or 0) - (b.round or 0)) > MOVED_M:
        out.append(f"round the outside {a.round or 0:.2f} to {b.round or 0:.2f} m")
    if abs(a.held - b.held) > MOVED_M:
        out.append(f"held {a.held:.2f} to {b.held:.2f} m")
    return out + [f"a warning less: {q}" for q in sorted(set(a.asked) - set(b.asked))] + [f"a warning more: {q}" for q in sorted(set(b.asked) - set(a.asked))]


def _walls_said(x: Outside) -> str:
    return "-" if x.held is None else f"{x.held:.2f} m, " + ("open" if x.is_open else f"closed, {x.round:.2f} m round")


def _wall_unsure(a: Outside, b: Outside, unsure: Sequence[tuple[str, Sequence[float]]]) -> str:
    """Where they do not close, what is missing may be anywhere: then any such thing that may be a wall counts, and not only one beside them."""
    sides = [s for x in (a, b) for faces in x.walls for s in _sides(faces)]
    hit = any(((a.is_open or b.is_open) and kind in MAKES_A_WALL) or any(to_side(p, *s) <= NEAR_M for s in sides) for kind, p in unsure)
    return "the AI was never shown a thing that may be part of them" if hit else ""


def _door_unsure(a: Outside, b: Outside, unsure: Sequence[tuple[str, Sequence[float]]]) -> str:
    hit = any(kind in MAKES_A_DOOR or any(math.dist(p, at) <= NEAR_M for x in (a, b) for at in x.door_at) for kind, p in unsure)
    return "the AI was never shown a thing that may be a door" if hit else ""


def _sides(faces: Sequence) -> Iterator[tuple]:
    return ((p, q) for face in faces for p, q in pairwise(face))


def to_side(p: Sequence[float], a: Sequence[float], b: Sequence[float]) -> float:
    """How far a point stands from a line between two others."""
    n2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2
    t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / n2)) if n2 else 0.0
    return math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))


def report(found: Sequence[tuple[str, Beside]]) -> list[str]:
    """`found`: each with the floor's name as it may be printed."""
    if not found:
        return ["", "No outside wall, no door, no total and nothing under \"Not measured\" was compared."]
    out = ["", "| Beside the rooms, by floor | Floors | Same | Moved | Not comparable |", "|---|---|---|---|---|"]
    for of in (OUTSIDE, *DOORS, TOTALS, MISSING):
        here = [x for _, x in found if x.of == of]
        n, none = Counter(x.result for x in here), sum(x.result == SAME and {x.before, x.after} <= {"0", "-"} for x in here)
        out.append(f"| {of} | {len(here)} | {n[SAME]}{f' ({none} with none on either side)' if none else ''} | {n[MOVED]} | {n[NOT]} |")
    out += ["", "The whole house counts as one floor more in the last two rows."]
    rest = [(s, x) for s, x in found if x.result != SAME]
    out += ["", "| House | Floor | Of | Before | After | What |", "|---|---|---|---|---|---|"] if rest else ["", "Of these nothing moved."]
    rest.sort(key=lambda y: y[1].result == NOT)
    return out + [f"| {x.house} | {s} | {x.of} | {x.before} | {x.after} | {x.result}: {x.what} |" for s, x in rest]


__all__ = ["WHOLE", "Beside", "Outside", "Told", "compare", "compare_told", "read", "read_told", "report", "to_side"]
