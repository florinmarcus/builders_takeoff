"""What a replay says beside the rooms, by floor (W1.515, issue 438 step 1c): the length round the outside, the metres of outside wall held, whether they close, and
the count of doors. Design: architecture/design/evals.md, "Replay". Each is same, moved or not comparable, in the same words as a room. What is said holds counts
and metres, never a place."""
from __future__ import annotations

import math
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

MOVED_M = 0.05                            # less is no move
NEAR_M = 0.3                              # a wall or a door this near a thing the AI was never shown may have been settled by it
# the names of the list's lines, the same in every version so far (`bim/joblist/doubts.py`); a version that names them otherwise is told, never passed
HELD, ROUND, DOORS = "Outside wall, length along the middle", "Outside wall, length round the outside", {"inside doors": "Inside door", "outside doors": "Outside door"}
OUTSIDE = "outside walls"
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
    unnamed: str = ""                     # what the list holds, and has no line of a name we know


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
        out.unnamed = OUTSIDE
    elif any(x.get("unit") == "nr" and "door" in x["item"].lower() and x["item"] not in DOORS.values() for x in lines):
        out.unnamed = "doors"
    return out


def compare(house: str, floor: str, a: Outside, b: Outside, whole: str, unsure: Sequence[tuple[str, Sequence[float]]]) -> Iterator[Beside]:
    """`whole`: why nothing of this floor can be compared. `unsure`: each thing the AI was never shown, by its kind of call and a place of it."""
    if a.held is not None or b.held is not None or OUTSIDE in (a.unnamed, b.unnamed):
        what = _walls_moved(a, b)
        why = whole or _renamed(a, b, OUTSIDE) or _wall_unsure(a, b, unsure)
        yield Beside(house, floor, OUTSIDE, NOT if why else MOVED if what else SAME, "; ".join(x for x in (why, *what) if x), _walls_said(a), _walls_said(b))
    for name in DOORS:
        n, m = a.doors.get(name, 0), b.doors.get(name, 0)
        if n or m or "doors" in (a.unnamed, b.unnamed):
            why = whole or _renamed(a, b, "doors") or _door_unsure(a, b, unsure)
            what = f"{abs(m - n)} {'more' if m > n else 'less'}" if m != n else ""
            yield Beside(house, floor, name, NOT if why else MOVED if what else SAME, "; ".join(x for x in (why, what) if x), str(n), str(m))


def _renamed(a: Outside, b: Outside, what: str) -> str:
    return f"a version holds {what}, and its list has no line of a name we know" if what in (a.unnamed, b.unnamed) else ""


def _walls_moved(a: Outside, b: Outside) -> list[str]:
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
        return ["", "No outside wall and no door was compared."]
    out = ["", "| Outside walls and doors, by floor | Same | Moved | Not comparable |", "|---|---|---|---|"]
    for of in (OUTSIDE, *DOORS):
        n = [sum(x.of == of and x.result == r for _, x in found) for r in (SAME, MOVED, NOT)]
        out.append(f"| {of} | {n[0]} | {n[1]} | {n[2]} |")
    rest = [(s, x) for s, x in found if x.result != SAME]
    out += ["", "| House | Floor | Of | Before | After | What |", "|---|---|---|---|---|---|"] if rest else ["", "Of the outside walls and the doors nothing moved."]
    rest.sort(key=lambda y: y[1].result == NOT)
    return out + [f"| {x.house} | {s} | {x.of} | {x.before} | {x.after} | {x.result}: {x.what} |" for s, x in rest]


__all__ = ["Beside", "Outside", "compare", "read", "report", "to_side"]
