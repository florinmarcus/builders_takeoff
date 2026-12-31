"""A saved reading without the walls a person said are none, and without the lines between spaces said to be one (design: architecture/design/questions.md, "A wall that is none", "One space").

The BIM model held is never edited: the wall leaves the reading, the spaces that touched it are found again between the walls left, by the same code that finds
every room (`bim/bimmodel/regions.py`), and the BIM model is built again from that, through the validator. Spaces that touched none of them stay as they were.
"""
from __future__ import annotations

import math
import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field
from itertools import combinations

from bim.bimmodel import Basis
from bim.bimmodel import geometry as g
from bim.bimmodel.regions import (
    ClosingLine,
    Pier,
    Region,
    body_of,
    empty_regions,
    free_ends,
)
from bim.bimmodel.room_rules import AREA_PCT, OVERLAP_M2
from bim.joblist.doubts import of_reader

LINES = ("open", "assumed", "other")      # a side of a room with no wall on it
SIZE = re.compile(r"m2 between its walls and|the sheet gives")          # a question of the reading that holds a room's size: worked out anew
PARTED = ("open", "assumed")              # the lines of ours that part two spaces where no wall is drawn
APART = re.compile(r"no wall is held between them")                     # a question of the reading that asks if two spaces are one, in other words than `joined`
ALONG_M = 0.01                            # two sides that share more than this are one line between two spaces
PLACE = re.compile(r" at \((-?[\d.]+), (-?[\d.]+)\)")


@dataclass(frozen=True)
class Body:
    """What `regions` needs of a wall: its name and its two faces, run the same way."""
    id: str
    face_a: tuple
    face_b: tuple


@dataclass
class Without:
    answers: dict
    into: dict[str, tuple[str, ...]] = field(default_factory=dict)            # a wall taken out, or spaces made one ("R1+R2"): the rooms that now stand there


def without(answers: dict, gone: Collection[str], up: Callable, one: Collection[tuple[str, ...]] = ()) -> Without:
    """The reading without these walls. `up`: a name's place in metres. A space that is now open to the outside is no room: it is listed as found, not closed.
    `one`: the rooms of each space said to be one; where no line of ours parts them nothing changes, and `into` does not name them."""
    gone, cut = [i for i in answers["walls"] if i in gone], {x: _between(answers["rooms"], x) for x in one}
    one, lines_out = [x for x in one if cut[x]], set().union(*cut.values())
    if not gone and not one:
        return Without(answers)
    before, rooms = [_body(i, w) for i, w in answers["walls"].items()], answers["rooms"]
    walls, out = [w for w in before if w.id not in gone], {w.id: [body_of(w)] for w in before if w.id in gone}
    old = {i: _shape(x) for i, x in rooms.items()}
    beside = {i for i, x in rooms.items() if any(e["kind"] in ("wall", "end") and e["id"] in out for loop in x["loops"] for e in loop)} | {i for x in one for i in x}
    piers = [Pier(x["id"], tuple(map(tuple, x["corners"]))) for x in answers["piers"]]
    drawn = {x.id for x in piers}
    lines = [ClosingLine(*x) for x in dict.fromkeys(_line(e) for x in rooms.values() for loop in x["loops"] for e in loop if e["kind"] in LINES and e["id"] not in drawn) if x not in lines_out]
    found: list[tuple[Region, list[str]]] = []
    for r in empty_regions(walls, lines, piers):              # type: ignore[arg-type]
        parts = [i for i, s in old.items() if g.shared_area(s, r.points) > rooms[i]["outline_m2"] / 2]
        if beside & set(parts) or any(g.shared_area(b, r.points) > OVERLAP_M2 for b in out.values()):
            found.append((r, parts))
    new, to = {}, {}
    for n, (r, parts) in enumerate(found):
        i = "+".join(parts) or f"R:{gone[0].replace('/', '.')}:{n}"
        new[i] = _room(answers, i, r, parts, up, any(set(x) <= set(parts) for x in one))
        to |= dict.fromkeys(parts, i)
    lost = [i for i in rooms if i in beside and i not in to]
    order = dict.fromkeys([*(to.get(i, i) for i in rooms if i not in lost), *new])
    a = {**answers, "walls": {i: w for i, w in answers["walls"].items() if i not in out}, "rooms": {i: new.get(i) or rooms[i] for i in order}}
    a["not_held"] = [x for x in a["not_held"] if not (x["what"] == "room" and x.get("names") and any(set(x["names"]) <= set(y["names"]) for y in new.values()))]
    a["not_held"] += [{"id": rooms[i]["region"], "what": "room", "at": _inside(old[i]), "names": rooms[i]["names"], "outline_m2": rooms[i]["outline_m2"], "message":
                       "It stood against what you said is no wall. With that out, it is open to the outside, and nothing we hold closes it."} for i in lost]
    stops = {(x.wall, x.start) for x in free_ends(before)}    # type: ignore[arg-type]
    outside = {i for i, w in answers["walls"].items() if w["external"]}                # their ends are asked about together: the ring no longer closes
    ends = [x for x in free_ends(walls) if (x.wall, x.start) not in stops and x.wall not in outside]             # type: ignore[arg-type]
    _follow(a, answers, out, to, lost, new)
    a["gaps"] = [*a["gaps"], *({"id": f"G:{n}", "from": x.wall, "to": None, "start": list(x.start), "end": None} for n, x in enumerate(ends))]
    a["questions"] += [{"id": f"Q:{n}", "cause": f"G:{n}, a wall's end that stands open: what stands there?", "elements": [f"G:{n}"]} for n in range(len(ends))]
    ones = {"+".join(x): here for x in one if (here := tuple(i for i, (_, parts) in zip(new, found, strict=True) if set(x) <= set(parts)))}
    return Without(a, ones | {w: tuple(i for i, (r, parts) in zip(new, found, strict=True) if g.shared_area(b, r.points) > OVERLAP_M2 or any(_names(rooms[p], w) for p in parts)) for w, b in out.items()})


def _line(e: dict) -> tuple:
    """A side with no wall on it, the same from both of its spaces."""
    return *sorted((tuple(e["from"]), tuple(e["to"]))), e["kind"], e["id"]


def _between(rooms: dict, one: Sequence[str]) -> set[tuple]:
    """The lines of ours that part these rooms from one another. None where they would not all be one space without them: all are joined, or none is."""
    sides = [(i, e) for i in one if i in rooms for loop in rooms[i]["loops"] for e in loop if e["kind"] in PARTED]
    shared = [(i, k, e, f) for (i, e), (k, f) in combinations(sides, 2) if i != k and _share(e, f)]
    reached = set(one[:1])
    while more := {x for i, k, *_ in shared if {i, k} & reached for x in (i, k)} - reached:
        reached |= more
    return {_line(x) for *_, e, f in shared for x in (e, f)} if reached == set(one) else set()


def _share(e: dict, f: dict) -> bool:
    """Whether two sides run on one line, over some length."""
    a, b, p, q = (tuple(x) for x in (e["from"], e["to"], f["from"], f["to"]))
    long = math.dist(a, b)
    if long < ALONG_M or max(g.distance_to_line(p, (a, b)), g.distance_to_line(q, (a, b))) > ALONG_M:
        return False
    s, t = sorted(g.dot(g.sub(x, a), g.sub(b, a)) / long for x in (p, q))
    return min(t, long) - max(s, 0.0) > ALONG_M


def _room(answers: dict, i: str, r: Region, parts: Sequence[str], up: Callable, is_one: bool = False) -> dict:
    """The space found again: what its parts agree on it keeps; what they do not, or what was said of one part only, is open again. `is_one`: a person said that its
    parts are one space. Then an area printed for one part, which that part has, says nothing of the whole."""
    of = [answers["rooms"][p] for p in parts]
    names = list(dict.fromkeys([*(n for x in of for n in x["names"]), *(n["name"] for n in answers["names_read"] if g.point_in(up(n["at"]), r.points)
                                                                       and not any(g.point_in(up(n["at"]), _shape(x)) for x in answers["rooms"].values()))]))
    sizes = [x["printed_m2"] for x in of if x["printed_m2"]]
    printed = sizes[0] if len(sizes) == 1 and len(names) < 2 else None       # printed for one name: of a space with two it says nothing

    def fit(area: float) -> bool:
        return abs(area - printed) / printed * 100 <= AREA_PCT
    if is_one and printed is not None and not fit(r.area) and any(x["printed_m2"] and fit(x["outline_m2"]) for x in of):
        printed = None
    checked = [printed] if printed is not None else sizes if len(sizes) > 1 and len(sizes) == len(of) else []             # what the whole is held against: its one print, or its parts' where each has one

    def one(key: str, other: str | None) -> str | None:
        said = {x[key] for x in of}
        return said.pop() if len(said) == 1 else other
    fits = printed is not None and fit(r.area)
    guess = any(e.kind == "assumed" for loop in r.loops for e in loop) or (bool(checked) and _apart(r.area, sum(checked))) or (
        not fits and any(x["outline_basis"] == Basis.ASSUMED.value and not _size_or_line(answers, p, x, parts, bool(checked)) for p, x in zip(parts, of, strict=True)))
    eye = any(x["outline_basis"] == Basis.BY_EYE.value for x in of)
    return {**(of[0] if of else {}), "region": "+".join(x["region"] for x in of) or f"RG:{i}", "is": "stair" if any(x["is"] == "stair" for x in of) else one("is", "room"), "names": names, "outline_m2": r.area,
            "outline_basis": (Basis.ASSUMED if guess else Basis.BY_EYE if eye else Basis.CALCULATED).value, "printed_m2": printed, "checked": checked, "ceiling": one("ceiling", "not said") if of else "not said",
            "loops": [[{"from": e.start, "to": e.end, "kind": e.kind, "id": e.id, "face": e.face} for e in loop] for loop in r.loops], "parts": {p: answers["rooms"][p] for p in parts}}


def _apart(area: float, printed: float) -> bool:
    return abs(area - printed) / printed * 100 > AREA_PCT


def _size_or_line(answers: dict, p: str, x: dict, parts: Sequence[str], checked: bool) -> bool:
    """Whether all that made this part's outline a guess is gone: a size that did not fit, where the whole is `checked` against the prints now, or a line between two parts that are one now."""
    asked = [q for q in answers["questions"] if {p, x["region"]} & set(q["elements"]) and of_reader(q["cause"])[0]]
    return bool(asked) and all(checked and SIZE.search(q["cause"]) or _inner(q, answers, parts) for q in asked)


def _inner(q: dict, answers: dict, parts: Sequence[str]) -> bool:
    """A question where the line between two spaces runs, or whether they are two, and both are one now."""
    on = {i for i, x in answers["rooms"].items() if {i, x["region"]} & set(q["elements"])}
    return (of_reader(q["cause"])[0] == "joined" or bool(APART.search(q["cause"]))) and len(on) > 1 and on <= set(parts)


def _follow(a: dict, was: dict, out: dict[str, list], to: dict[str, str], lost: Sequence[str], new: dict[str, dict]) -> None:
    """The reading's questions, without those that hung on the walls taken out, on a space that is gone, or on what is worked out anew."""
    calls = {k for i in out for k in (i, was["walls"][i]["id"])}
    calls |= {x["id"] for x in was["gaps"] if x.get("start") and _nearest(was, x["start"]) in out}
    dead = calls | {k for i in lost for k in (i, was["rooms"][i]["region"])}
    now = {k: a["rooms"][n]["region"] for i, n in to.items() for k in (i, was["rooms"][i]["region"])}
    held = {k for i, n in to.items() if a["rooms"][n].get("checked") for k in (i, was["rooms"][i]["region"])}          # the parts of a space that was held against their prints
    spaces, keep = {k for i, x in was["rooms"].items() for k in (i, x["region"])}, []
    for q in was["questions"]:
        kind, left = of_reader(q["cause"])[0], list(dict.fromkeys(now.get(e, e) for e in q["elements"] if e not in dead))
        at = PLACE.search(q["cause"])
        if (q["elements"] and not left) or (kind == "open_end" and calls & set(q["elements"])) or (SIZE.search(q["cause"]) and (about := set(q["elements"]) & spaces) and about <= held) or any(
                _inner(q, was, list(x["parts"])) for x in new.values()):
            continue
        if kind == "side" and set(left) & set(now.values()) and not any(e["kind"] == "assumed" for x in a["rooms"].values() if x["region"] in left for loop in x["loops"] for e in loop):
            continue
        if kind == "space" and at and any(g.point_in((float(at[1]), float(at[2])), _shape(x)) for x in new.values()):
            continue
        keep.append({**q, "elements": left})
    for i, x in new.items():
        if (prints := x["checked"]) and _apart(x["outline_m2"], sum(prints)):
            each = f" ({' + '.join(f'{p:.2f}' for p in prints)})" if len(prints) > 1 else ""
            keep.append({"id": f"Q:{i}", "cause": f"This space is {x['outline_m2']:.2f} m2 between its walls and {sum(prints):.2f} m2 printed{each}: is a wall missed, or one in the wrong place?", "elements": [x["region"]]})
    a["questions"] = keep


def _nearest(a: dict, p: Sequence[float]) -> str:
    return min(a["walls"], key=lambda i: min(math.dist(p, g.midpoint(*(tuple(a["walls"][i][f][end]) for f in ("face_a", "face_b")))) for end in (0, 1)))


def _names(x: dict, wall: str) -> bool:
    return any(e["kind"] in ("wall", "end") and e["id"] == wall for loop in x["loops"] for e in loop)


def _shape(x: dict) -> list:
    return [[tuple(e["from"]) for e in loop] for loop in x["loops"]]


def _inside(shape: list) -> tuple[float, float]:
    return tuple(g.area_where([shape], all)[1])


def _body(i: str, w: dict) -> Body:
    a, b = (tuple(map(tuple, w[f])) for f in ("face_a", "face_b"))
    return Body(i, a, b if g.dot(g.sub(a[1], a[0]), g.sub(b[1], b[0])) > 0 else b[::-1])


__all__ = ["Without", "without"]
