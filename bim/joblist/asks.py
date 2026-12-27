"""The questions put to the estimator, and what each answer does (design: architecture/design/quantities.md, "Questions put to the estimator").

An answer changes the list by a run of the same code, never by hand. Until it comes the list stands on `meanwhile`, and the lines it touches say they wait.
"""
from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from bim.bimmodel import Basis
from bim.bimmodel import geometry as g
from bim.joblist.by_eye import Ref, is_room

UNKNOWN = "unknown"                       # "I don't know": the question stays open
SCALING, SKIRTING, APART, SPLIT, CEILING = "scaling", "skirting", "apart", "split", "ceiling"
CHOICES = {                               # what each kind can be answered with, and what the code does with it
    SCALING: ("yes", "no"),               # may sizes be measured off the plan? no: every length and area is a question
    SKIRTING: ("all", "not wet", "not wet, not behind units"),
    APART: ("in", "apart", "in, no skirting"),        # is this room in the totals?
    SPLIT: ("one", "two"),                # one open space, or two rooms at a line
    CEILING: ("flat", "sloping"),
}


@dataclass(frozen=True)
class Ask:
    number: int                           # as the estimator sees it
    kind: str
    text: str
    says: Mapping[str, str]               # each choice, in the estimator's words
    meanwhile: str                        # the choice the list stands on until there is an answer
    rooms: tuple[tuple[str, Ref], ...] = ()           # (storey, room); skirting: the wet rooms
    units: tuple[tuple[str, Ref], ...] = ()           # skirting: the rooms with units along the walls
    corner: tuple[float, float] | None = None         # split: the corner of the outline the line runs from
    along: str = "y"                      # split: the way it runs, "x" or "y"
    answer: str | None = None             # one of the choices, UNKNOWN, or none yet

    def __post_init__(self) -> None:
        if set(self.says) != set(CHOICES[self.kind]) or self.meanwhile not in self.says or self.answer not in (None, UNKNOWN, *self.says):
            raise ValueError(f"question {self.number}: {self.kind} is answered with one of {CHOICES[self.kind]} or '{UNKNOWN}'")
        if self.kind == SPLIT and (self.along not in ("x", "y") or self.corner is None or not self.rooms):
            raise ValueError(f"question {self.number}: a split names its room, the corner its line runs from, and the way it runs, x or y")

    @property
    def waits(self) -> bool:
        return self.answer in (None, UNKNOWN)

    @property
    def choice(self) -> str:
        return self.meanwhile if self.waits else self.answer

    @property
    def said(self) -> str | None:
        return None if self.waits else self.says[self.answer]


def answered(asks: Sequence[Ask], answers: Mapping[str, str]) -> tuple[Ask, ...]:
    """The questions with the answers put on them: `{"3": "apart"}`. An answer to no question is an error."""
    if set(answers) - {str(a.number) for a in asks}:
        raise ValueError(f"no question {sorted(set(answers) - {str(a.number) for a in asks})}")
    return tuple(replace(a, answer=answers.get(str(a.number), a.answer)) for a in asks)


def split(answers: dict, a: Ask, up) -> dict | None:
    """The reading with one open space parted in two by a straight line from a corner of its outline. None: it could not be. `up`: a name's place in metres."""
    for rid, room in answers["rooms"].items():
        loops = [[tuple(e["from"]) for e in loop] for loop in room["loops"]]
        if not any(is_room(ref, room["names"], loops) for _, ref in a.rooms):
            continue
        axis = 0 if a.along == "y" else 1
        line = min(loops[0], key=lambda p: math.dist(p, a.corner))[axis]
        parts = [_side(room["loops"][0], axis, line, way) for way in (-1, 1)]
        if len(room["loops"]) > 1 or not all(parts):
            return None
        printed = room["printed_m2"]                          # of the whole: neither half may keep it, so it is checked against their sum
        both = sum(g.shoelace_area([tuple(e["from"]) for e in part]) for part in parts)
        known = Basis(room["outline_basis"])                  # an answer settles where the line runs, and no other doubt
        basis = (Basis.ASSUMED if a.waits else known if known in (Basis.ASSUMED, Basis.BY_EYE) else Basis.SAID).value
        out = {}
        for i, x in answers["rooms"].items():
            if i != rid:
                out[i] = x
                continue
            for n, part in enumerate(parts, 1):
                shape = [[tuple(e["from"]) for e in part]]
                names = [z["name"] for z in answers["names_read"] if z["name"] in room["names"] and g.point_in(up(z["at"]), shape)]
                out[f"{i}/{n}"] = {**room, "region": f"{room['region']}/{n}", "was": room["region"], "names": names, "loops": [part], "outline_m2": g.shoelace_area(shape[0]),
                                   "outline_basis": basis, "asked": a.number, "printed_m2": None, "printed_whole": (printed, both) if printed else room.get("printed_whole", (None, both))}
        return {**answers, "rooms": out}
    return None


NEAR = 0.002                              # a side this near the line lies on it


def _side(loop: Sequence[dict], axis: int, line: float, way: int) -> list[dict]:
    """The part of the outline on one side of the line, its cut closed by an open edge."""
    pts = [tuple(e["from"]) for e in loop]
    turn = sum(g.cross(p, q) for p, q in zip(pts, pts[1:] + pts[:1], strict=True))
    kept = []
    for e in loop:
        p, q = tuple(e["from"]), tuple(e["to"])
        dp, dq = (p[axis] - line) * way, (q[axis] - line) * way
        if abs(dp) <= NEAR and abs(dq) <= NEAR:               # along the line: it bounds the part that lies on the room's side of it
            u = g.sub(q, p)
            into = (-u[1], u[0]) if turn > 0 else (u[1], -u[0])
            if into[axis] * way > 0:
                kept.append({**e, "from": p, "to": q})
            continue
        if max(dp, dq) <= NEAR:
            continue
        if min(dp, dq) < -NEAR:
            t = dp / (dp - dq)
            cut = tuple(a + (b - a) * t for a, b in zip(p, q, strict=True))
            p, q = (cut, q) if dp < 0 else (p, cut)
        kept.append({**e, "from": p, "to": q})
    out = []
    for e, after in zip(kept, kept[1:] + kept[:1], strict=True):
        out.append(e)
        if math.dist(e["to"], after["from"]) > 0.01:
            out.append({"from": e["to"], "to": after["from"], "kind": "open", "id": None, "face": None})
    return out


__all__ = ["APART", "CEILING", "CHOICES", "SCALING", "SKIRTING", "SPLIT", "UNKNOWN", "Ask", "answered", "split"]
